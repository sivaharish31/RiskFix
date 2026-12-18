# RiskFix Backend

Spring Boot 4.2.0 backend for the RiskFix AI compliance and audit intelligence platform.

## Prerequisites

| Tool | Version |
|------|---------|
| Java | 21+ (tested with JBR 25) |
| Maven | 3.9+ (included as `mvnw`) |
| MySQL | 8.4 (service on port 3308) |

## Configuration

Copy the example properties file and fill in your database credentials:

```bash
cp src/main/resources/application.properties.example src/main/resources/application.properties
```

Edit `application.properties`:

| Property | Default | Description |
|----------|---------|-------------|
| `spring.datasource.url` | `jdbc:mysql://127.0.0.1:3308/riskfix_db?...` | MySQL connection URL |
| `spring.datasource.username` | `root` | Database user |
| `spring.datasource.password` | *(set this)* | Database password |
| `riskfix.ai-service.url` | `http://localhost:8000` | AI & Memory service base URL |
| `server.port` | `8080` | Backend HTTP port |

Create the database before starting:

```sql
CREATE DATABASE riskfix_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

## Running

**Start order:** AI service (port 8000) → Backend (port 8080) → Frontend (port 5173)

```bash
# Terminal 2 — after AI service is running
./mvnw spring-boot:run
```

Or using an installed Maven:

```bash
mvn spring-boot:run
```

Verify startup:

```bash
curl http://localhost:8080/api/health
# {"status":"UP","aiService":"UP","hindsight":"UP"}
```

## Running Tests

Tests run against H2 in-memory — no live MySQL required:

```bash
./mvnw clean test
```

## Building a JAR

```bash
./mvnw -DskipTests package
java -jar target/backend-0.0.1-SNAPSHOT.jar
```

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/documents/upload` | Upload PDF or DOCX (multipart field: `file`) |
| `GET` | `/api/documents` | List all documents |
| `GET` | `/api/findings` | List all findings |
| `GET` | `/api/controls` | List all controls |
| `POST` | `/api/chat` | Chat with the AI agent (`{"question":"..."}`) |
| `GET` | `/api/memory/recent?limit=20` | Recent Hindsight memories |
| `GET` | `/api/memory/search?q=access` | Search Hindsight memories |
| `GET` | `/api/health` | Backend + AI service health status |

## Demo Data

On first startup, three Nexora Technologies findings are seeded automatically:

| Code | Finding | Status | Evidence |
|------|---------|--------|----------|
| FIND-001 | Inconsistent privileged access reviews | REMEDIATED | VERIFIED |
| FIND-002 | Missing backup restoration evidence | IN_PROGRESS | PENDING_VERIFICATION |
| FIND-003 | Incomplete data retention documentation | IN_PROGRESS | MISSING |

**Golden demo question:** "Did we have any previous problems with access control, and are they resolved?"

## Architecture

```
controller/   HTTP layer — maps requests to services, returns DTOs
service/      Business logic — text extraction, document pipeline, entity mapping
client/       AiMemoryClient — RestClient wrapper for the Python AI service
entity/       JPA entities (Document, Finding, Control, Evidence + enums)
repository/   Spring Data JPA repositories
dto/          Java records for API responses; Lombok DTOs for AI layer
exception/    GlobalExceptionHandler + typed exceptions
config/       CorsConfig, RestClientConfig, DataSeeder
```
