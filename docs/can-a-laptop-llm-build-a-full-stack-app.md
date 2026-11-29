# Can a Laptop LLM Build a Full-Stack App?

*November 2026*

Yes. A language model running on a high-end consumer laptop powered the coding agent that built ProcureFlow, a procurement app, from a written brief. By the end of the project, someone on the local network could sign in and get a supplier quote. The harder question came when the app recommended a supplier. Could a buyer trust its choice? [Deployment checks](../reports/docker-packaging-progress.md)

## What ran on the laptop?

A Windows laptop with a GeForce RTX 5080 Laptop GPU and 16 GB of video memory ran a quantized version of Inkling 2 Mini. The setup split the work across two environments. Claude Code ran in a Linux virtual machine, where it could edit the project and run tests. It sent its model requests over the local network to llama.cpp on the laptop. Once built, ProcureFlow handled purchases through its own application code. [Hardware and model details](local-llm-case-study.md)

## From a written brief to a running app

The operator supplied the purchasing rules. The agent had to carry them through a React and TypeScript interface, a FastAPI backend, and a SQLite database. Consider one rule with consequences across those layers. When several employees submit purchases at once, each can see enough money for their own request even though the department cannot afford them all. The server has to reserve the money as it accepts each submission. [Project brief](../prompt.md) · [Architecture](architecture.md)

In a load test, 25 simulated employees each submitted a ₹59,000 request against a single ₹4 lakh budget. There was enough money for six. The API accepted exactly six, declined the other 19 for insufficient funds, and reported ₹46,000 still available. A reviewer could calculate the expected outcome from the brief before running the test. [Load-test results](../reports/performance.md)

The operator then requested a security review. The agent recorded 17 findings and made fixes, including moving tax calculation to the server. After the operator approved deployment, a single Docker container served the frontend and API on a trusted local network and ran the mock supplier internally. All nine stored quotes survived a restart of the same container. [Security review and fixes](../reports/security-remediation-progress.md) · [Packaging and deployment](../reports/docker-packaging-progress.md)

## What 92 backend tests and 35 frontend tests missed

All 127 tests passed. Then a walkthrough tried a decision a buyer might actually face. One mock supplier quoted ₹9,014.40 for a single monitor arm it reported as out of stock. A second quoted ₹40,155.75 for ten available arms, about ₹4,016 each. ProcureFlow picked the first supplier as the best price because it compared order totals. The buyer needed to know which supplier could fill the same order and at what price. [Test results](../reports/security-remediation-progress.md) · [Walkthrough](local-llm-case-study.md#a-supplier-recommendation-that-compares-unequal-orders)

![ProcureFlow compares one monitor arm with ten and marks both supplier quotes as successful](images/local-llm-case-study/supplier-comparison.png)

*Vendor #5 is the supplier quoting one arm. The result rows show both totals and omit stock availability.*

The backend test gave both vendors the same item and quantity, then used the lowest total in the API response as its expected winner. The implementation and the test agreed because they used the same rule. The browser test fetched a quote but never clicked **Compare quotes**. An acceptance test written from the buyer’s perspective would ask for ten arms from each supplier and check which could actually deliver ten. [Backend comparison test](../backend/tests/test_supplier.py#L137-L152) · [Browser quotation test](../frontend/e2e/quotations.spec.ts#L4-L27)

## What a developer can take from this run

For a developer with a 16 GB laptop GPU, ProcureFlow gives a concrete November 2026 example of how far locally hosted inference can take a project. With a person supplying the brief, requesting review, and authorizing deployment, the agent carried one application through implementation, fixes, and a working LAN deployment with a mock supplier. The budget test suggests a useful way to judge the result. Work out what the software should decide before asking it for an answer. Six affordable requests gave the reviewer that independent check. Ten deliverable monitor arms would have given the buyer one too.
