import asyncio

import mistralai.workflows as workflows


async def main() -> None:
    workflows_client = workflows.get_client()
    workflow_classes = workflows.discover_all_workflows_in_package("worker.workflows")
    await workflows_client.run_worker(workflow_classes)


if __name__ == "__main__":
    asyncio.run(main())
