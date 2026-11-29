# Building and auditing ProcureFlow with a local LLM

In a concurrent load test, 25 simulated employees submitted ₹59,000 purchase requests against the same ₹4 lakh departmental budget. ProcureFlow accepted six, declined the other 19 for insufficient funds, and reconciled the ledger to ₹3,54,000 reserved and ₹46,000 available. In a separate walkthrough, the same application labeled an out-of-stock offer for one monitor arm the “Best price” in a comparison with ten in-stock arms. Both outcomes matter when judging what a local coding agent can deliver. [Budget load test](../reports/performance.md)

## From the procurement brief to a running application

Claude Code ran in a Linux VM and sent inference requests over the local network to llama.cpp on a Windows laptop. The server ran quantized Inkling 2 Mini (`Inkling-2-Mini-UD-Q4_K_M`) on a GeForce RTX 5080 Laptop GPU with 16 GB of VRAM. The retained coding sessions identify that model during the initial build, security review, fixes, and packaging. The model served the development agent. At runtime, ordinary application code enforces the procurement rules. [NVIDIA laptop GPU specifications](https://www.nvidia.com/en-us/geforce/laptops/50-series/#specs)

The brief specified a purchase workflow with role-based access and an approval threshold. Requests up to ₹1 lakh including tax needed a department manager’s approval. Above that threshold, finance also had to approve. Procurement officers could convert approved requests into purchase orders and mark them fulfilled. The agent implemented the workflow with a React and TypeScript frontend, a FastAPI backend backed by SQLite, and a mock supplier service reached over HTTP. [Project brief](../prompt.md), [Architecture](architecture.md)

![A ProcureFlow request with itemized costs, tax, and two recorded approvals](images/local-llm-case-study/request-approval.png)

*A seeded ₹1,53,823.76 request shows both manager and finance approvals.*

A submission reserved funds. Rejection or eligible cancellation released them, a purchase order moved them to committed spend, and fulfillment recorded actual spend. The backend stored money as integer paise, used transactions for financial updates, and enforced one purchase order per request with a database constraint. The load test exercised simultaneous submissions against a single limited budget and checked the balance through the API. [Architecture](architecture.md), [Budget load test](../reports/performance.md)

![ProcureFlow finance view with allocated, reserved, committed, actual, and available funds](images/local-llm-case-study/finance-budget.png)

*The finance view shows portfolio totals and the Engineering department balance using test data.*

## Security fixes and deployment

The operator asked the agent to conduct a separate security review. Its static review and dependency scans recorded 17 findings, including a placeholder session-signing secret, missing login throttling, client-controlled tax, and insufficient access scoping on purchase-order exports and quotation records. The agent added a startup guard for the signing secret, throttled failed logins, moved tax authority to the server, scoped access to the existing roles, and moved browser sessions to HTTP-only cookies. It also updated or removed flagged dependencies and added regression tests. The hardened build recorded 92 passing backend tests and 35 passing frontend unit tests. [Audit](../reports/security-audit.md), [Remediation and verification](../reports/security-remediation-progress.md)

A multi-stage Docker build bundled the compiled frontend, FastAPI API, and mock supplier into a 322 MB image. The container ran as a non-root user, published one HTTP port, kept the mock supplier on internal loopback, and received its signing secret at startup. Packaging exposed a regression in the browser deep-link fallback that shadowed a backend test route. The agent corrected the routing and reran the suite. After the operator authorized the cutover, the container started on the LAN. The deployment report records a successful login, a supplier quote, and SQLite data surviving a restart of the same container. [Dockerfile](../Dockerfile), [Packaging and deployment report](../reports/docker-packaging-progress.md)

## A supplier recommendation that compares unequal orders

The brief asked the app to compare price, availability, and delivery. The comparison endpoint accepted an item and quantity for each vendor, validated the rows individually, and ranked successful responses by raw order total. The UI told buyers to add the same item but let them change the item and quantity between additions. An out-of-stock response remained eligible for the price and delivery rankings. [Brief](../prompt.md#L93-L99), [Comparison schema](../backend/app/schemas.py#L238-L246), [Ranking logic](../backend/app/routers/quotations.py#L64-L111), [Comparison UI](../frontend/src/pages/Quotations.tsx#L49-L114)

In a disposable run with demo data, CloudHost Solutions quoted ₹9,014.40 for one arm and reported it out of stock. OfficeMart Supplies quoted ₹40,155.75 for ten in-stock arms, about ₹4,016 each. The UI displayed both quotes as “Success” and named CloudHost by vendor ID as the best price. It omitted stock and delivery days from the result rows even though the API returned both. A buyer would get a more useful result from a shared item and quantity, explicit stock and delivery fields, and recommendations limited to eligible offers.

![ProcureFlow compares one and ten monitor arms and labels the one-unit quote the best price](images/local-llm-case-study/supplier-comparison.png)

*Captured from the disposable app with its mock supplier. CloudHost appears as vendor #5 in the result.*

## What the tests missed

The backend comparison test requested the same item and quantity from both vendors. It then computed the expected winner by taking the minimum of the prices returned by the API. That assertion detects disagreements between the winner field and the response rows. It leaves the returned prices and the eligibility of each offer unchecked. The browser test fetched a single quote, then marked the case skipped when supplier failure simulation was disabled. The run with simulation enabled exercised the warning banner. Both runs omitted the **Compare quotes** action. [Backend comparison test](../backend/tests/test_supplier.py#L137-L152), [Browser quotation test](../frontend/e2e/quotations.spec.ts#L4-L27), [Verification report](../reports/security-remediation-progress.md)

Fixed supplier responses would give the ranking test an independent expected winner. A case where an unavailable supplier offers the lowest price could show that availability changes the recommendation. A separate case could check that unequal quantities are rejected. Splitting success, comparison, and supplier failure into separate browser tests would give each behavior its own result.

## A draft that promises the wrong approval route

The security fix moved tax calculation to the server. The draft form still used 18% for its preview and based its approval message on that estimate. With the server configured for 12% in the disposable run, a subtotal of ₹85,000 produced a browser preview of ₹1,00,300 and a message requiring both manager and finance approval. The saved draft came back at ₹95,200, below the finance threshold. Having the server return the preview total and approval route from the same rules as the saved draft would keep those two screens in agreement. A test near the approval threshold with a nondefault tax rate would exercise that contract. [Draft form](../frontend/src/pages/RequestNew.tsx#L19-L27), [Server configuration](../backend/app/config.py#L35-L37), [Request creation](../backend/app/routers/requests.py#L76-L95), [Approval rule](../backend/app/services/workflow_service.py#L23-L25)

## What this case says about local and frontier models

ProcureFlow establishes that a local model on a high-end consumer laptop can take a specified business workflow from an initial prompt through implementation, a security audit with fixes, and a running container. The operator supplied the procurement policy, requested the audit, approved the packaging plan, and authorized the cutover. The deployment used demo accounts, a mock supplier, plain HTTP on a trusted LAN, and SQLite inside the container. Real procurement would require durable storage and backups, encrypted access, and validation with real suppliers. [Deployment scope](../reports/docker-packaging-progress.md)

METR reported in November 2026 that public frontier agents often matched or exceeded skilled human baselines on well-defined coding and optimization tasks. Its evaluations also found weaker judgment when feedback was limited. SlopCodeBench found that coding agents frequently accumulated structural complexity and redundant code while extending their own solutions through changing requirements. These results give context for evaluating the local run. A ProcureFlow-specific performance gap would require a matched run on the same tasks with the same acceptance criteria. [METR capability evaluation](https://metr.org/blog/2026-11-20-q4-2026-capability-update/), [SlopCodeBench](https://arxiv.org/abs/2603.24755v2)

The most revealing acceptance cases are already in the repository audit. A buyer should be able to compare equivalent orders, see why a vendor is eligible, and get the same approval route before and after saving a request. Those cases would measure whether a coding agent carries the business rules through the API, interface, and tests.

## Source notes

The repository review used revision `5413246`. The initial implementation is in commits `c7323b2` through `be5fbfe`. The security changes are in `06c8dc1` and `117c506`, and the Docker packaging is in `10d8f61`. The approval and finance figures are cropped from the [user guide capture](images/request-detail.png) and [finance verification capture](../screenshots/finance-budget.png). The supplier comparison and tax results were reproduced in a loopback-only disposable container seeded with demo data.
