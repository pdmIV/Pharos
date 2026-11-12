"""Explicit archive import: python scripts/import_archive.py --help."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.config import Settings
from app.database import database
from app.documents.storage import save_document
from app.providers.termscockpit import TermsCockpitProvider
from app.providers.git_archive import GitArchiveProvider
from app.providers.live_web import LiveWebsiteProvider
from app.schemas import PolicyMetadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["git", "cockpit", "live"], required=True)
    parser.add_argument("--repository", help="Git checkout path, or remote URL for Terms Cockpit")
    parser.add_argument("--path", help="Document path inside the archive")
    parser.add_argument("--policy-id", required=True)
    parser.add_argument("--service", required=True)
    parser.add_argument("--policy-type", default="Privacy Policy")
    parser.add_argument("--source-url")
    parser.add_argument("--limit", type=int, default=2)
    args = parser.parse_args()
    settings = Settings()
    metadata = PolicyMetadata(policy_id=args.policy_id, service_name=args.service, policy_type=args.policy_type, repository=args.repository, document_path=args.path, source_url=args.source_url, provenance="live_website" if args.provider == "live" else "real_archive")
    client = None
    if args.provider == "cockpit":
        if not args.repository:
            parser.error("--repository must be an explicitly chosen repository URL")
        try:
            from termscockpit import TermsCockpit
        except ImportError:
            parser.error('Install the optional dependency with pip install -e "./backend[cockpit]"; alternatively use --provider git.')
        client = TermsCockpit(track_changes=True, repo_url=args.repository)
        provider = TermsCockpitProvider(client)
        matches = [p for p in provider.list_policies() if p.document_path.replace("\\", "/") == (args.path or "")]
        if not matches:
            parser.error("Document path is absent from the selected Terms Cockpit repository")
        provider_id = matches[0].policy_id
    elif args.provider == "git":
        if not args.repository or not args.path:
            parser.error("Git import requires --repository and --path")
        provider = GitArchiveProvider(Path(args.repository), [metadata])
        provider_id = args.policy_id
    else:
        provider = LiveWebsiteProvider([metadata], settings.trusted_policy_urls)
        provider_id = args.policy_id
    engine, sessions = database(settings.database_url)
    try:
        documents = [provider.fetch(provider_id)] if args.provider == "live" else [provider.get_version(provider_id, v.version_id) for v in provider.list_versions(provider_id)[-max(1, args.limit):]]
        with sessions.begin() as db:
            for doc in documents:
                doc.policy_id = args.policy_id
                save_document(db, doc)
        print(f"Imported {len(documents)} version(s) for {args.policy_id}.")
    finally:
        if client:
            client.close()
        engine.dispose()


if __name__ == "__main__":
    main()
