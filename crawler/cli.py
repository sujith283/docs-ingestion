import argparse, asyncio, yaml
from .pipeline import run_all

def main():
    p = argparse.ArgumentParser("docs-ingestor")
    p.add_argument("-c","--config", default="docs_sources.yaml", help="YAML file with sources")
    args = p.parse_args()

    with open(args.config, "r", encoding="utf-8") as f:
        entries = yaml.safe_load(f)

    asyncio.run(run_all(entries))

if __name__ == "__main__":
    main()
