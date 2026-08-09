import os
import shutil
import tempfile
import git
from pathlib import Path
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Antigravity-GitHub-Architect-MCP", description="GitHub Repository Analysis Tool for AI to clone, read, and understand entire codebases")

# Directory to hold cloned repositories
REPOS_DIR = os.path.join(os.path.expanduser("~"), ".antigravity", "github_mcp_repos")
os.makedirs(REPOS_DIR, exist_ok=True)

def get_repo_path(repo_name: str) -> str:
    # Sanitize repo name
    safe_name = repo_name.replace("/", "_").replace("\\", "_")
    return os.path.join(REPOS_DIR, safe_name)

@mcp.tool()
def ingest_repository(repo_url: str, github_token: str = None) -> str:
    """
    Clones a GitHub repository into local memory for analysis and returns the file tree structure.
    If it's a private repo, provide a github_token.
    """
    try:
        # Extract repo name from url, e.g. https://github.com/user/repo -> user/repo
        if repo_url.endswith(".git"):
            repo_url = repo_url[:-4]
        repo_name = "/".join(repo_url.split("/")[-2:])
        
        target_path = get_repo_path(repo_name)
        
        # If it already exists, pull latest
        if os.path.exists(target_path):
            repo = git.Repo(target_path)
            origin = repo.remotes.origin
            origin.pull()
        else:
            # Modify URL for token if provided
            clone_url = repo_url
            if github_token:
                # e.g. https://<token>@github.com/user/repo
                clone_url = clone_url.replace("https://", f"https://{github_token}@")
            
            git.Repo.clone_from(clone_url, target_path, depth=1)
            
        # Generate file tree
        tree = []
        for root, dirs, files in os.walk(target_path):
            if '.git' in dirs:
                dirs.remove('.git') # don't visit .git directories
            
            level = root.replace(target_path, '').count(os.sep)
            indent = ' ' * 4 * (level)
            tree.append(f"{indent}{os.path.basename(root)}/")
            subindent = ' ' * 4 * (level + 1)
            for f in files:
                tree.append(f"{subindent}{f}")
                
        tree_str = "\n".join(tree[:1000]) # limit output length to prevent context explosion
        if len(tree) > 1000:
            tree_str += "\n... (truncated)"
            
        return f"Successfully ingested {repo_name}.\n\nFile Tree:\n{tree_str}"
        
    except Exception as e:
        return f"Failed to ingest repository: {str(e)}"

@mcp.tool()
def read_repository_file(repo_name: str, file_path: str) -> str:
    """
    Reads the content of a specific file inside an ingested repository.
    Args:
        repo_name: The name of the repo (e.g., 'user/repo')
        file_path: The relative path to the file inside the repo (e.g., 'src/main.py')
    """
    try:
        target_path = get_repo_path(repo_name)
        if not os.path.exists(target_path):
            return f"Error: Repository '{repo_name}' not found. Please ingest it first."
            
        full_path = os.path.join(target_path, file_path)
        # Security check: ensure path is within the repo directory
        if not os.path.abspath(full_path).startswith(os.path.abspath(target_path)):
            return "Error: Path traversal detected."
            
        with open(full_path, "r", encoding="utf-8") as f:
            content = f.read()
            
        return content
    except Exception as e:
        return f"Failed to read file: {str(e)}"

@mcp.tool()
def search_codebase(repo_name: str, query: str) -> str:
    """
    Searches for a specific string or function name across all files in the ingested repository.
    """
    try:
        target_path = get_repo_path(repo_name)
        if not os.path.exists(target_path):
            return f"Error: Repository '{repo_name}' not found. Please ingest it first."
            
        results = []
        for root, dirs, files in os.walk(target_path):
            if '.git' in dirs:
                dirs.remove('.git')
            
            for file in files:
                # Skip common binary/compiled extensions
                if file.endswith(('.png', '.jpg', '.pyc', '.exe', '.dll', '.so', '.bin')):
                    continue
                    
                full_path = os.path.join(root, file)
                try:
                    with open(full_path, "r", encoding="utf-8") as f:
                        lines = f.readlines()
                        for i, line in enumerate(lines):
                            if query.lower() in line.lower():
                                rel_path = os.path.relpath(full_path, target_path)
                                results.append(f"{rel_path}:{i+1} -> {line.strip()}")
                except:
                    pass # ignore decoding errors on binary files
                    
        if not results:
            return "No matches found."
            
        results_str = "\n".join(results[:100]) # Limit to 100 results
        if len(results) > 100:
            results_str += "\n... (truncated)"
            
        return results_str
    except Exception as e:
        return f"Search failed: {str(e)}"

if __name__ == "__main__":
    mcp.run()
