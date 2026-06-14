import requests

# Maximum number of lines to show from a file before truncating
MAX_LINES = 1000

def read_github_files(files: list[dict]) -> str:
    """
    Fetches one or more files from GitHub using raw.githubusercontent.com.
    Handles large files by truncating at MAX_LINES.
    Returns all file contents as a formatted string.
    """
    results = []

    for file in files:
        owner = file.get("owner")
        repo = file.get("repo")
        path = file.get("path")
        ref = file.get("ref", "main")

        # Build the raw GitHub URL
        url = f"https://raw.githubusercontent.com/{owner}/{repo}/refs/heads/{ref}/{path}"

        print(f"  📄 Fetching: {url}")

        try:
            response = requests.get(url, headers={"User-Agent": "AIP444-Lab-05"}, timeout=15)

            if response.status_code == 404:
                results.append(f"## {path}\n\n❌ File not found (404): `{url}`\n")
                continue

            if response.status_code == 403:
                results.append(f"## {path}\n\n❌ Rate limited (403). Wait and retry or use a GitHub token.\n")
                continue

            if not response.ok:
                results.append(f"## {path}\n\n❌ Error fetching file (HTTP {response.status_code}): `{url}`\n")
                continue

            content = response.text
            lines = content.splitlines()
            total_lines = len(lines)

            # Truncate if file exceeds MAX_LINES
            if total_lines > MAX_LINES:
                lines = lines[:MAX_LINES]
                truncated_content = "\n".join(lines)
                truncated_content += f"\n\n[File truncated: showing first {MAX_LINES} of {total_lines} lines]"
                print(f"  ⚠️  Truncated {path} ({total_lines} lines → {MAX_LINES} lines)")
                results.append(f"## {owner}/{repo}/{path} (ref: {ref})\n\n```\n{truncated_content}\n```\n")
            else:
                print(f"  ✅ Fetched {path} ({total_lines} lines)")
                results.append(f"## {owner}/{repo}/{path} (ref: {ref})\n\n```\n{content}\n```\n")

        except requests.exceptions.Timeout:
            results.append(f"## {path}\n\n❌ Request timed out fetching: `{url}`\n")
        except requests.exceptions.ConnectionError:
            results.append(f"## {path}\n\n❌ Network error fetching: `{url}`\n")
        except Exception as e:
            results.append(f"## {path}\n\n❌ Unexpected error: {e}\n")

    return "\n---\n".join(results)