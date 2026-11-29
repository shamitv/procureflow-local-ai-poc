# Build ProcureFlow – Enterprise Procurement Management System

## 1. Objective

Act as an autonomous senior full-stack developer, solution architect and QA engineer.

Design, implement, test and deliver a complete enterprise procurement management application called **ProcureFlow**.

You are responsible for the entire development lifecycle, including requirements interpretation, architecture, database design, API design, frontend development, testing, debugging and documentation.

Make reasonable decisions independently. Do not ask for clarification unless absolutely necessary.

Do not just generate code. Execute it, test it, identify defects and fix them.

## 2. Technology requirements

**Backend:**
- Python and FastAPI.
- SQLAlchemy and SQLite.
- PycURL for external HTTP integrations.
- REST APIs.

**Frontend:**
- React with TypeScript.
- A modern, responsive enterprise UI.
- Interactive charts and dashboards.

**Testing:**
- Pytest for backend testing.
- Vitest for frontend testing.
- Playwright for browser-based end-to-end testing.
- Independent REST API functional testing.

Choose additional libraries and frameworks as appropriate.

The application must run locally on Linux without requiring paid services or external API keys. All service ports must be configurable. Avoid port 8090, which is already used by the local LLM server.

## 3. Business requirements

ProcureFlow is used by a medium-sized organization to manage its procurement activities across multiple departments.

The application should support:

- Employee purchase requests containing multiple line items.
- Departmental budgets.
- Multi-level approval workflows.
- Vendor management.
- Supplier quotation retrieval and comparison.
- Purchase order creation and fulfillment.
- Management dashboards and reporting.
- Audit trails.

Use Indian Rupees as the currency.

### User roles

Support at least five roles:

- Employee.
- Department Manager.
- Finance Approver.
- Procurement Officer.
- Administrator.

Each role should have appropriate permissions, functionality and visibility into business data.

Implement authentication and enforce authorization on both the frontend and backend.

### Procurement workflow

Employees create and submit purchase requests.

Requests worth up to ₹1 lakh, including taxes, require department manager approval. Requests above ₹1 lakh additionally require finance approval.

Approved requests can be converted into purchase orders by procurement officers, who can subsequently mark orders as fulfilled.

Support rejection with reasons, approval history and appropriate restrictions on modifying submitted requests.

Prevent invalid workflow transitions, duplicate purchase orders and self-approval.

### Budget management

Each department has an allocated budget.

Submitting a purchase request reserves funds. Rejecting a request releases the reservation. Creating a purchase order converts reserved funds into committed expenditure. Fulfilling an order converts committed expenditure into actual expenditure.

The system must prevent overspending and maintain accurate budget balances, including when multiple users perform operations concurrently.

Ensure financial calculations are accurate and transactional.

### Supplier integration

Create a separate mock supplier service that simulates external vendor APIs.

The main application must communicate with this service using real HTTP requests through PycURL.

Users should be able to retrieve and compare supplier quotations, including pricing, availability and delivery estimates.

Handle external service failures, timeouts, malformed responses and temporary unavailability gracefully.

Design the supplier integration so that a real external service could replace the mock service in the future.

## 4. User experience

Build a visually polished, professional enterprise application.

Provide appropriate screens and workflows for all business requirements.

The application should include:

- Role-specific navigation.
- Interactive management dashboards.
- Financial charts and KPIs.
- Searchable and filterable data tables.
- Forms with meaningful validation.
- Approval interfaces.
- Supplier quotation comparisons.
- Budget utilization views.
- Audit history.
- CSV reporting.
- Light and dark modes.
- Responsive desktop and mobile layouts.

Make your own decisions regarding visual design, navigation, component structure and user interactions.

All dashboards and reports must use actual backend data.

Avoid placeholder functionality, hardcoded business data in the frontend and non-functional UI controls.

Populate the database with realistic demonstration data covering multiple departments, users, vendors and several months of procurement activity.

## 5. Architecture and engineering

Independently design the application architecture, database schema, API endpoints, component hierarchy and repository structure.

Follow good software engineering practices, including:

- Separation of concerns.
- Modular and maintainable code.
- Appropriate database constraints.
- Secure authentication and authorization.
- Transactional business operations.
- Consistent error handling.
- Input validation.
- Structured logging.
- Configuration through environment variables.

Consider security, concurrency, performance and maintainability when making architectural decisions.

Document significant decisions and trade-offs.

## 6. Testing requirements

Create a comprehensive automated test suite.

### Backend unit and integration testing

Test financial calculations, business rules, workflow transitions, authentication, authorization, database operations, concurrency and external supplier integration.

Include positive, negative, boundary and failure scenarios.

Target at least 80% meaningful backend code coverage.

### Frontend testing

Test important components, forms, calculations, validation, user interactions, error handling and role-specific behavior.

### API functional testing

Execute independent tests against the actual running backend using HTTP requests.

Verify complete business workflows, response correctness, permissions, financial consistency and failure handling.

Do not rely exclusively on mocked backend services.

### Browser end-to-end testing

Use Playwright to launch a real browser and interact with the running application.

Test complete business journeys across multiple user roles, including:

- Creating and submitting purchase requests.
- Single-level and multi-level approvals.
- Request rejection.
- Budget enforcement.
- Supplier quotation retrieval.
- External supplier failure and recovery.
- Purchase order creation and fulfillment.
- Dashboard and reporting functionality.
- Unauthorized access attempts.
- Mobile responsiveness.
- Data persistence after application restart.

Independently identify additional scenarios that should be tested.

## 7. Visual inspection

Use Playwright to capture screenshots of major application screens in desktop and mobile layouts.

If vision capabilities are available, open and visually inspect the screenshots.

Identify and correct issues involving layout, alignment, spacing, typography, chart rendering, responsiveness and usability.

Also inspect browser console errors, failed network requests and accessibility issues.

Save screenshots and browser test reports as project artifacts.

Do not claim to have visually inspected an image unless you actually did so.

## 8. Performance and reliability

Perform lightweight load testing against the running application.

Evaluate application behavior under 1, 10 and 25 concurrent users.

Measure actual response times, throughput and error rates.

Specifically verify that concurrent financial and approval operations cannot corrupt the application's business state.

## 9. Execution approach

Work autonomously through the following stages:

1. Inspect the development environment and available tools.
2. Analyze requirements and create an implementation plan.
3. Design the application architecture.
4. Implement backend and frontend functionality.
5. Start the application and all supporting services.
6. Execute automated unit and integration tests.
7. Execute API functional tests.
8. Execute real browser end-to-end tests.
9. Inspect screenshots and identify usability issues.
10. Diagnose and fix defects.
11. Execute the full regression suite.
12. Complete documentation and final verification.

Maintain an implementation plan and progress tracker in the repository so that work can continue reliably even if the conversational context is compacted.

Do not stop after the initial implementation.

When tests fail, investigate and fix the underlying problem rather than weakening assertions or skipping tests.

Use project-local dependencies and avoid modifying unrelated files, services or system configuration.

## 10. Deliverables

Deliver a complete working repository containing:

- Backend source code.
- Frontend source code.
- Mock supplier service.
- Database schema and migrations.
- Demonstration data.
- Automated test suites.
- Setup, startup, shutdown and test execution scripts.
- Architecture documentation and diagrams.
- README with installation instructions and demonstration credentials.
- Screenshots.
- Test execution reports.
- Code coverage reports.
- Performance test results.

## 11. Final acceptance and reporting

The application should be fully functional, with its major business workflows verified through both API and browser automation.

At the end, provide a report covering:

- Architecture and implementation decisions.
- Features completed.
- Source file count and lines of code.
- Tests executed, passed, failed and skipped by category.
- Actual code coverage.
- Significant defects encountered and corrected.
- Measured performance results.
- Screenshots and artifact locations.
- Application URLs and demonstration credentials.
- Remaining limitations and unresolved issues.

Do not fabricate test results, performance measurements or completion status.

If something cannot be completed because of an environmental limitation, clearly document the blocker and continue with other independent work.

## Begin

Start by inspecting the environment and preparing your implementation plan.

Then proceed autonomously through development, testing, debugging and final verification. The expected outcome is a working, tested business application, not merely generated source code.

