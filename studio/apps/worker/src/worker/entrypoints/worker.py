import asyncio
import sys
from pathlib import Path

# rend le package "worker" importable quel que soit le cwd du conteneur
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import mistralai.workflows as workflows


async def main() -> None:
    workflow_classes = workflows.discover_all_workflows_in_package("worker.workflows")
    task = workflows.run_worker(workflow_classes)  # API 3.20 : fonction module, renvoie une Task
    if task is not None:
        await task


if __name__ == "__main__":
    asyncio.run(main())
