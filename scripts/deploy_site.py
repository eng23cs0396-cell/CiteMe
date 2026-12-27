"""Deploy site/ via Git push (Cloudflare Pages auto-deploy) and verify live HTTP 200 URLs."""

from __future__ import annotations

import argparse
import subprocess
import sys

import httpx

from config.settings import PROJECT_ROOT, get_settings

EXPECTED_PATHS = [
    "/",
    "/robots.txt",
    "/sitemap.xml",
    *[f"/pages/page-{i:02d}.html" for i in range(1, 11)],
]


def verify_live_urls(base_url: str, timeout_seconds: float = 15.0) -> list[tuple[str, int | str]]:
    """Request every expected public path and return `(url, status_or_error)`."""
    base = base_url.rstrip("/")
    results: list[tuple[str, int | str]] = []
    with httpx.Client(timeout=timeout_seconds, follow_redirects=True) as client:
        for path in EXPECTED_PATHS:
            url = f"{base}{path}"
            try:
                resp = client.get(url)
                results.append((url, resp.status_code))
            except httpx.HTTPError as exc:
                results.append((url, f"ERROR: {exc}"))
    return results


def git_push_site(commit_message: str) -> None:
    """Stage site/, commit if changes exist, and push to origin to trigger Cloudflare Pages."""
    subprocess.run(["git", "add", "site/"], cwd=PROJECT_ROOT, check=True)
    diff = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=PROJECT_ROOT, check=False)
    if diff.returncode == 0:
        print("No staged changes under site/ to commit.")
        return
    subprocess.run(["git", "commit", "-m", commit_message], cwd=PROJECT_ROOT, check=True)
    subprocess.run(["git", "push"], cwd=PROJECT_ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Deploy and verify Cardamom Kiln on Cloudflare Pages.")
    parser.add_argument("--base-url", default=None, help="Override SITE_BASE_URL from .env")
    parser.add_argument("--verify-only", action="store_true", help="Only HTTP-check live URLs")
    parser.add_argument(
        "--message",
        default="chore(site): deploy Cardamom Kiln update",
        help="Git commit message when pushing site/",
    )
    args = parser.parse_args()

    settings = get_settings()
    base_url = (args.base_url or settings.site_base_url).rstrip("/")

    if not args.verify_only:
        print("Committing and pushing site/ to trigger Cloudflare Pages deploy...")
        git_push_site(args.message)

    print(f"Checking live URLs at {base_url} ...")
    results = verify_live_urls(base_url)
    failures = 0
    for url, status in results:
        ok = status == 200
        if not ok:
            failures += 1
        mark = "OK" if ok else "FAIL"
        print(f"  [{mark}] {status}  {url}")

    if failures:
        print(f"\n{failures} URL(s) failed verification.", file=sys.stderr)
        sys.exit(1)
    print(f"\nAll {len(results)} URLs returned HTTP 200.")


if __name__ == "__main__":
    main()
