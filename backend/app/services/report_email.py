import base64
import json
import urllib.error
import urllib.request


RESEND_API_URL = "https://api.resend.com/emails"
RESEND_TEST_SENDER = "CARBONWISE <onboarding@resend.dev>"
RESEND_ATTACHMENT_LIMIT = 40 * 1024 * 1024


class ReportEmailDeliveryError(RuntimeError):
    pass


class ReportEmailTooLargeError(ReportEmailDeliveryError):
    pass


def _resend_error_message(body: bytes) -> str:
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "Resend returned an error."
    message = payload.get("message") if isinstance(payload, dict) else None
    return message[:300] if isinstance(message, str) else "Resend returned an error."


def send_report_email(
    *,
    api_key: str,
    recipient: str,
    subject: str,
    pdf_content: bytes,
    xlsx_content: bytes,
) -> str:
    attachments = [
        {
            "filename": "carbonwise-calculation-report.pdf",
            "content": base64.b64encode(pdf_content).decode("ascii"),
        },
        {
            "filename": "carbonwise-calculation-report.xlsx",
            "content": base64.b64encode(xlsx_content).decode("ascii"),
        },
    ]
    if sum(len(item["content"]) for item in attachments) > RESEND_ATTACHMENT_LIMIT:
        raise ReportEmailTooLargeError(
            "The PDF and Excel attachments exceed Resend's 40 MB limit."
        )

    body = json.dumps(
        {
            "from": RESEND_TEST_SENDER,
            "to": [recipient],
            "subject": subject,
            "text": "The selected CARBONWISE scenario reports are attached as PDF and Excel files.",
            "attachments": attachments,
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        RESEND_API_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise ReportEmailDeliveryError(
            f"Resend rejected the report email (HTTP {error.code}): "
            f"{_resend_error_message(error.read())}"
        ) from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise ReportEmailDeliveryError(
            "Could not connect to Resend. Check backend network access and try again."
        ) from error

    if not isinstance(result, dict) or not isinstance(result.get("id"), str):
        raise ReportEmailDeliveryError("Resend returned an invalid response.")
    return result["id"]
