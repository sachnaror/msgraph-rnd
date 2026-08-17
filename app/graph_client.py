from pathlib import Path
from typing import Any

import httpx
import msal

from app.config import Settings


GRAPH_BASE_URL = "https://graph.microsoft.com/v1.0"


class GraphClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._application = msal.ConfidentialClientApplication(
            client_id=settings.azure_client_id,
            client_credential=settings.azure_client_secret,
            authority=f"https://login.microsoftonline.com/{settings.azure_tenant_id}",
        )

    async def list_messages(self, limit: int = 10) -> list[dict[str, Any]]:
        response = await self._request(
            "GET",
            f"/users/{self.settings.graph_mailbox}/messages",
            params={
                "$top": limit,
                "$select": "id,internetMessageId,conversationId,conversationIndex,subject,from,receivedDateTime",
                "$orderby": "receivedDateTime desc",
            },
        )
        return response.get("value", [])

    async def get_message(self, message_id: str) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"/users/{self.settings.graph_mailbox}/messages/{message_id}",
            params={
                "$select": (
                    "id,internetMessageId,conversationId,conversationIndex,subject,from,toRecipients,"
                    "ccRecipients,receivedDateTime,hasAttachments,bodyPreview"
                )
            },
        )

    async def get_message_mime(self, message_id: str) -> str:
        return await self._request_text(
            "GET", f"/users/{self.settings.graph_mailbox}/messages/{message_id}/$value"
        )

    async def get_attachments(self, message_id: str) -> list[dict[str, Any]]:
        response = await self._request(
            "GET",
            f"/users/{self.settings.graph_mailbox}/messages/{message_id}/attachments",
            params={"$select": "id,name,contentType,size,isInline"},
        )
        return response.get("value", [])

    async def download_attachment(self, message_id: str, attachment_id: str, filename: str) -> Path:
        content = await self._request_bytes(
            "GET",
            f"/users/{self.settings.graph_mailbox}/messages/{message_id}/attachments/{attachment_id}/$value",
        )
        safe_filename = Path(filename).name or attachment_id
        destination = self.settings.attachment_directory / message_id / safe_filename
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        return destination

    async def reply(self, message_id: str, comment: str) -> None:
        await self._request(
            "POST",
            f"/users/{self.settings.graph_mailbox}/messages/{message_id}/reply",
            json={"comment": comment},
            expect_json=False,
        )

    async def create_subscription(self, expiration_datetime: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/subscriptions",
            json={
                "changeType": "created",
                "notificationUrl": self.settings.graph_webhook_url,
                "resource": f"users/{self.settings.graph_mailbox}/mailFolders('Inbox')/messages",
                "expirationDateTime": expiration_datetime,
                "clientState": self.settings.graph_client_state,
            },
        )

    async def renew_subscription(self, subscription_id: str, expiration_datetime: str) -> dict[str, Any]:
        return await self._request(
            "PATCH",
            f"/subscriptions/{subscription_id}",
            json={"expirationDateTime": expiration_datetime},
        )

    async def delta_messages(self, delta_link: str | None = None) -> dict[str, Any]:
        if delta_link:
            return await self._request_absolute("GET", delta_link)
        return await self._request(
            "GET",
            f"/users/{self.settings.graph_mailbox}/mailFolders('Inbox')/messages/delta",
        )

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        expect_json: bool = True,
    ) -> dict[str, Any]:
        response = await self._send(method, f"{GRAPH_BASE_URL}{path}", params=params, json=json)
        return response.json() if expect_json and response.content else {}

    async def _request_absolute(self, method: str, url: str) -> dict[str, Any]:
        response = await self._send(method, url)
        return response.json() if response.content else {}

    async def _request_text(self, method: str, path: str) -> str:
        response = await self._send(method, f"{GRAPH_BASE_URL}{path}")
        return response.text

    async def _request_bytes(self, method: str, path: str) -> bytes:
        response = await self._send(method, f"{GRAPH_BASE_URL}{path}")
        return response.content

    async def _send(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        token = self._get_access_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Prefer": 'IdType="ImmutableId"',
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.request(method, url, headers=headers, **kwargs)
        response.raise_for_status()
        return response

    def _get_access_token(self) -> str:
        result = self._application.acquire_token_for_client(scopes=["https://graph.microsoft.com/.default"])
        if "access_token" not in result:
            message = result.get("error_description", result.get("error", "Token acquisition failed"))
            raise RuntimeError(f"Microsoft Graph token acquisition failed: {message}")
        return result["access_token"]
