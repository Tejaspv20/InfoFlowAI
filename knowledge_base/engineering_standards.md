# Engineering & Development Standards

## Development Environment Setup

### Standard Toolchain
| Tool | Version | Purpose |
|------|---------|---------|
| Git | Latest | Version control |
| VS Code | Latest | Primary IDE |
| IntelliJ IDEA | 2024.x | Java/Kotlin development |
| Docker Desktop | Latest | Containerization |
| Node.js | LTS (20.x) | Frontend and tooling |
| Python | 3.11+ | Backend and ML services |
| Java | 17 LTS | Enterprise services |
| Go | 1.22+ | Infrastructure and CLI tools |
| Terraform | 1.6+ | Infrastructure as Code |
| kubectl | Latest | Kubernetes management |

### Setup Guide
1. Install Git and configure with company email: `git config --global user.email "name@company.internal"`
2. Clone repos from GitLab: git.company.internal
3. Install Docker Desktop and configure with company container registry
4. Set up AWS CLI with SSO: `aws sso login --profile technova-dev`
5. Install pre-commit hooks: `pre-commit install` in each repo
6. Configure VPN for access to internal services

## Code Standards

### General Principles
- Write clean, readable, self-documenting code
- Follow the principle of least surprise
- Prefer composition over inheritance
- Keep functions small (max 30 lines recommended)
- Max file length: 500 lines (refactor if exceeding)
- DRY (Don't Repeat Yourself) but don't over-abstract

### Naming Conventions
| Element | Style | Example |
|---------|-------|---------|
| Variables/Functions | camelCase (JS), snake_case (Python) | `getUserName`, `get_user_name` |
| Classes | PascalCase | `UserService`, `OrderProcessor` |
| Constants | UPPER_SNAKE_CASE | `MAX_RETRIES`, `API_TIMEOUT` |
| Files | kebab-case or snake_case | `user-service.ts`, `user_service.py` |
| Database tables | snake_case | `user_profiles`, `order_items` |

### Code Review Process
1. Developer creates a Merge Request (MR) on GitLab
2. Assign minimum 2 reviewers (at least 1 senior engineer)
3. All CI checks must pass before review
4. Reviewers approve or request changes within 24 hours
5. Author addresses all comments
6. Squash merge into main branch
7. Delete source branch after merge

### Commit Message Format
```
type(scope): brief description

[optional body]

[optional footer]
```
Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`, `perf`
Example: `feat(auth): add SSO login support for Google Workspace`

## Architecture Standards

### Microservices Guidelines
- Each service should have a single, well-defined responsibility
- Services communicate via REST APIs (synchronous) or message queues (asynchronous)
- API versioning: URL path versioning (e.g., `/api/v1/users`)
- Circuit breaker pattern for inter-service calls
- Health check endpoint required: `GET /health`
- OpenAPI spec required for all REST APIs

### Database Standards
- PostgreSQL for relational data (default)
- MongoDB for document-oriented data
- Redis for caching and session management
- Database migrations managed through version-controlled scripts
- No direct database access in production — always go through the service API
- Database naming: `svc_<service_name>_<environment>`

### API Design
- RESTful design principles
- JSON request/response format
- Consistent error response format: `{ "error": { "code": "...", "message": "..." } }`
- Pagination for list endpoints: `?page=1&limit=20`
- Rate limiting on all public endpoints
- Authentication: JWT tokens (OAuth 2.0)
- API documentation: Swagger/OpenAPI 3.0

## Testing Standards

### Coverage Requirements
| Test Type | Minimum Coverage | Tool |
|-----------|-----------------|------|
| Unit Tests | 80% | Jest, PyTest, JUnit |
| Integration Tests | Key workflows | Supertest, TestContainers |
| E2E Tests | Critical paths | Cypress, Playwright |
| Performance Tests | Key APIs | k6, JMeter |

### Testing Best Practices
- Write tests before or alongside feature code (TDD encouraged)
- Tests should be independent and repeatable
- Use factories/fixtures for test data (never hardcode)
- Mock external dependencies
- Integration tests should use TestContainers for databases
- E2E tests run in CI on every MR

## CI/CD Pipeline

### Standard Pipeline Stages
1. **Build**: Compile code, build Docker image
2. **Lint**: Code style checks (ESLint, Pylint, Checkstyle)
3. **Test**: Unit tests, integration tests
4. **Security Scan**: SAST (SonarQube), dependency check (Snyk)
5. **Deploy to Staging**: Automatic on main branch
6. **E2E Tests**: Run against staging
7. **Deploy to Production**: Manual approval required

### Deployment
- **GitLab CI/CD** for all pipelines
- **Kubernetes (EKS)** for production workloads
- **Helm charts** for Kubernetes deployments
- **Feature flags** via LaunchDarkly for gradual rollouts
- **Blue-green deployments** for zero-downtime releases
- Rollback: Automated rollback on health check failure

## Incident Management

### Severity Levels
| Level | Definition | Response Time | Examples |
|-------|-----------|---------------|---------|
| SEV1 | Service down, all users affected | 15 minutes | Production outage, data breach |
| SEV2 | Major feature broken, many users affected | 30 minutes | Payment system down, auth failure |
| SEV3 | Minor feature broken, workaround available | 2 hours | Reporting bug, UI glitch |
| SEV4 | Cosmetic issue, no business impact | 24 hours | Typo, minor styling issue |

### On-Call
- Engineering teams maintain 24/7 on-call rotation
- On-call rotation: 1 week per engineer (managed via PagerDuty)
- On-call compensation: ₹5,000/week + incident bonus
- Escalation path: Primary on-call → Secondary → Engineering Manager → VP Engineering

### Postmortem
- Required for all SEV1 and SEV2 incidents
- Blameless — focus on process improvement, not blame
- Template: Available on Confluence → Incident Management
- Published within 5 working days of incident resolution
- Action items tracked in Jira with assigned owners and deadlines

## Contact
- Engineering Operations: eng-ops@company.internal
- Architecture Review Board: arb@company.internal
- Security Team: security@company.internal
- DevOps/SRE: devops@company.internal
- VP Engineering: David Park — david.park@company.internal
