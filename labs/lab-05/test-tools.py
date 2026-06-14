from tools import read_github_files

def test():
    print("Testing read_github_files...\n")

    # Test 1: Valid file
    print("Test 1: Fetching microsoft/vscode package.json")
    content = read_github_files([
        {
            "owner": "microsoft",
            "repo": "vscode",
            "path": "package.json",
            "ref": "main"
        }
    ])
    print(content[:500])
    print("...\n")

    # Test 2: File that doesn't exist
    print("Test 2: Non-existent file")
    content = read_github_files([
        {
            "owner": "microsoft",
            "repo": "vscode",
            "path": "this-file-does-not-exist.txt",
            "ref": "main"
        }
    ])
    print(content)

    # Test 3: Multiple files
    print("Test 3: Multiple files")
    content = read_github_files([
        {"owner": "microsoft", "repo": "vscode", "path": "README.md", "ref": "main"},
        {"owner": "microsoft", "repo": "vscode", "path": ".gitignore", "ref": "main"},
    ])
    print(content[:500])

if __name__ == "__main__":
    test()