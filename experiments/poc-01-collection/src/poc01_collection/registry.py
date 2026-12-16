from __future__ import annotations

from .contracts import SourceCapability, SourcePolicy


HANOI_PORTAL = SourcePolicy(
    source_key="GOV-HN-01",
    display_name="Cổng thông tin điện tử Hà Nội",
    homepage="https://hanoi.gov.vn/",
    allowed_hosts=frozenset({"hanoi.gov.vn"}),
    permission_state="public_url_checked; automated_access_not_approved",
    terms_state="terms_not_directly_verified",
    live_opt_in=False,
)

HANOI_DATAFILES = SourcePolicy(
    source_key="GOV-HN-03",
    display_name="Tệp dữ liệu công khai Hà Nội",
    homepage="https://datafiles.hanoi.gov.vn/",
    allowed_hosts=frozenset({"datafiles.hanoi.gov.vn"}),
    permission_state="public_pdf_url_checked; automated_access_not_approved",
    terms_state="terms_not_directly_verified",
    live_opt_in=False,
    max_response_bytes=10 * 1024 * 1024,
)


CAPABILITIES = {
    HANOI_PORTAL.source_key: SourceCapability(
        listing=True,
        detail=True,
        pdf_attachment=True,
        conditional_get=False,
        live_checked=False,
        notes="Search-indexed official HTML and public PDF links; direct automated fetch was not enabled.",
    ),
    HANOI_DATAFILES.source_key: SourceCapability(
        listing=False,
        detail=True,
        pdf_attachment=False,
        conditional_get=False,
        live_checked=False,
        notes="Official PDF URL was readable through research search/open; no crawler permission or cadence was established.",
    ),
}


def get_source_policy(source_key: str) -> SourcePolicy:
    for policy in (HANOI_PORTAL, HANOI_DATAFILES):
        if policy.source_key == source_key:
            return policy
    raise KeyError(source_key)
