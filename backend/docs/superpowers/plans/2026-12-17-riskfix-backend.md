# RiskFix Backend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the full Spring Boot backend for RiskFix — entities, read-only endpoints, document upload pipeline (PDF/DOCX extraction), AI service client, chat proxy, memory proxy, health endpoint, and demo data seeder — all wired to the frozen API contract.

**Architecture:** Spring MVC (synchronous) with Spring Data JPA for persistence; `RestClient` (Spring 6.1+) for AI service HTTP calls; constructor-injected services and controllers; DTOs separate from JPA entities throughout. Demo data seeded at startup via `ApplicationRunner`; tests run against H2 in-memory to remove MySQL dependency from CI.

**Tech Stack:** Java 21, Spring Boot 4.2.0, Spring WebMVC, Spring Data JPA, MySQL 8.4 (port 3308), H2 (test), Lombok, Apache PDFBox 3.0.3, Apache POI 5.3.0, JUnit 5 / Mockito / MockMvc.

**Spec:** `docs/API-CONTRACT.md`, `docs/TEAM-PLAN.md`

---

## Global Constraints

- Modify only `backend/` — never touch `frontend/`, `ai-memory/`, `docs/`, root files.
- Package root: `com.riskfix`; sub-packages: `config`, `controller`, `dto`, `entity`, `exception`, `repository`, `service`, `client`.
- All endpoints exactly as per API contract — zero field-name changes.
- Error shape exactly: `{ "error": "...", "message": "...", "retryable": true }`.
- CORS allow-origin: `http://localhost:5173` only.
- AI base URL property: `riskfix.ai-service.url=http://localhost:8000`.
- AI service timeout: 20 seconds (connect 5s, read 20s).
- Max upload size: 10 MB; minimum extracted text: 200 characters.
- PDFBox 3.0.3 API: use `Loader.loadPDF()` not `PDDocument.load()`.
- POI 5.3.0: `XWPFDocument` / `XWPFWordExtractor` for DOCX.
- Never persist unvalidated LLM output: drop and log any finding with blank code, unknown severity, or unknown status enum.
- If AI is down during upload: return 200 with `findingsExtracted: 0`, status `UPLOADED`, log warning — no 500.
- `memoriesUsed`: pass through from AI unchanged; if AI returns nothing, `usedMemory: false`, `memoriesUsed: []` — never invent.
- All demo records: `demoData = true`. FIND-001 `REMEDIATED`/`VERIFIED`, FIND-002 `IN_PROGRESS`/`PENDING_VERIFICATION`, FIND-003 `IN_PROGRESS`/`MISSING`.
- No hardcoded DB credentials — `application.properties` is gitignored; commit only `application.properties.example`.
- Spring Boot 4.x test annotations: use `@MockitoBean` (not `@MockBean`).
- `spring.jpa.hibernate.ddl-auto=update` for production; `create-drop` for test H2.

---

## Review Focus

1. AI service down during upload — backend must return HTTP 200 (not 500) with `findingsExtracted: 0` and a warning message; test: `DocumentControllerTest.uploadWhenAiDownReturns200`.
2. AI returns finding with unknown severity enum value — backend must drop it, not throw, not persist; test: `DocumentServiceTest.invalidAiSeverityDropped`.
3. Uploaded file has <200 chars extracted text (scanned PDF) — backend returns 400 `NO_TEXT_EXTRACTED`; test: `DocumentControllerTest.uploadScannedPdfReturns400`.
4. `memoriesUsed` from AI must arrive at client unchanged — ChatController must not re-map or truncate; test: `ChatControllerTest.memoriesUsedPassedThrough`.
5. Unsupported file type (e.g. `.txt`) — backend returns 400 `UNSUPPORTED_FILE_TYPE`; test: `DocumentControllerTest.uploadUnsupportedTypeReturns400`.

---

## File Map

### Modified
- `backend/pom.xml` — fix bogus test artifacts, add H2 test, PDFBox, POI
- `backend/src/main/resources/application.properties` — add MySQL + app config
- `backend/src/test/java/com/riskfix/RiskFixBackendApplicationTests.java` — sanity context load test with H2

### Created — config
- `backend/src/main/java/com/riskfix/config/CorsConfig.java`
- `backend/src/main/java/com/riskfix/config/RestClientConfig.java`
- `backend/src/main/java/com/riskfix/config/DataSeeder.java`

### Created — enums (in entity package)
- `backend/src/main/java/com/riskfix/entity/DocumentStatus.java` — UPLOADED|PROCESSING|PROCESSED|FAILED
- `backend/src/main/java/com/riskfix/entity/FindingSeverity.java` — LOW|MEDIUM|HIGH|CRITICAL
- `backend/src/main/java/com/riskfix/entity/FindingStatus.java` — OPEN|IN_PROGRESS|REMEDIATED|VERIFIED
- `backend/src/main/java/com/riskfix/entity/ControlStatus.java` — ACTIVE|NEEDS_REVIEW|FAILING
- `backend/src/main/java/com/riskfix/entity/EvidenceStatus.java` — MISSING|PENDING_VERIFICATION|VERIFIED|OUTDATED

### Created — entities
- `backend/src/main/java/com/riskfix/entity/Document.java`
- `backend/src/main/java/com/riskfix/entity/Finding.java`
- `backend/src/main/java/com/riskfix/entity/Control.java`
- `backend/src/main/java/com/riskfix/entity/Evidence.java`

### Created — repositories
- `backend/src/main/java/com/riskfix/repository/DocumentRepository.java`
- `backend/src/main/java/com/riskfix/repository/FindingRepository.java`
- `backend/src/main/java/com/riskfix/repository/ControlRepository.java`
- `backend/src/main/java/com/riskfix/repository/EvidenceRepository.java`

### Created — DTOs (public API responses)
- `backend/src/main/java/com/riskfix/dto/DocumentDto.java`
- `backend/src/main/java/com/riskfix/dto/FindingDto.java`
- `backend/src/main/java/com/riskfix/dto/ControlDto.java`
- `backend/src/main/java/com/riskfix/dto/MemoryItemDto.java`
- `backend/src/main/java/com/riskfix/dto/ChatResponseDto.java`
- `backend/src/main/java/com/riskfix/dto/ChatRecordDto.java`
- `backend/src/main/java/com/riskfix/dto/UploadResponseDto.java`
- `backend/src/main/java/com/riskfix/dto/HealthResponseDto.java`
- `backend/src/main/java/com/riskfix/dto/ChatRequest.java`
- `backend/src/main/java/com/riskfix/dto/ErrorResponse.java`

### Created — DTOs (AI service layer)
- `backend/src/main/java/com/riskfix/dto/ai/AiHealthResponse.java`
- `backend/src/main/java/com/riskfix/dto/ai/AiExtractRequest.java`
- `backend/src/main/java/com/riskfix/dto/ai/AiExtractResponse.java`
- `backend/src/main/java/com/riskfix/dto/ai/AiRetainRequest.java`
- `backend/src/main/java/com/riskfix/dto/ai/AiRetainResponse.java`
- `backend/src/main/java/com/riskfix/dto/ai/AiAnswerRequest.java`
- `backend/src/main/java/com/riskfix/dto/ai/AiAnswerResponse.java`
- `backend/src/main/java/com/riskfix/dto/ai/ExtractedFinding.java`
- `backend/src/main/java/com/riskfix/dto/ai/ExtractedControl.java`
- `backend/src/main/java/com/riskfix/dto/ai/ExtractedEvidence.java`

### Created — exceptions
- `backend/src/main/java/com/riskfix/exception/GlobalExceptionHandler.java`
- `backend/src/main/java/com/riskfix/exception/DocumentProcessingException.java`
- `backend/src/main/java/com/riskfix/exception/UnsupportedFileTypeException.java`
- `backend/src/main/java/com/riskfix/exception/AiServiceException.java`

### Created — services
- `backend/src/main/java/com/riskfix/service/FindingService.java`
- `backend/src/main/java/com/riskfix/service/ControlService.java`
- `backend/src/main/java/com/riskfix/service/DocumentService.java`
- `backend/src/main/java/com/riskfix/service/TextExtractionService.java`

### Created — client
- `backend/src/main/java/com/riskfix/client/AiMemoryClient.java`

### Created — controllers
- `backend/src/main/java/com/riskfix/controller/DocumentController.java`
- `backend/src/main/java/com/riskfix/controller/FindingController.java`
- `backend/src/main/java/com/riskfix/controller/ControlController.java`
- `backend/src/main/java/com/riskfix/controller/ChatController.java`
- `backend/src/main/java/com/riskfix/controller/MemoryController.java`
- `backend/src/main/java/com/riskfix/controller/HealthController.java`

### Created — tests and resources
- `backend/src/test/resources/application.properties` — H2 datasource, ddl-auto=create-drop
- `backend/src/test/java/com/riskfix/service/FindingServiceTest.java`
- `backend/src/test/java/com/riskfix/service/DocumentServiceTest.java`
- `backend/src/test/java/com/riskfix/service/TextExtractionServiceTest.java`
- `backend/src/test/java/com/riskfix/controller/FindingControllerTest.java`
- `backend/src/test/java/com/riskfix/controller/DocumentControllerTest.java`
- `backend/src/test/java/com/riskfix/controller/ChatControllerTest.java`

### Created — documentation
- `backend/src/main/resources/application.properties.example`
- `backend/README.md`

---

## Task 1: Fix pom.xml and configure datasource

**Files:**
- Modify: `backend/pom.xml`
- Modify: `backend/src/main/resources/application.properties`
- Create: `backend/src/main/resources/application.properties.example`
- Create: `backend/src/test/resources/application.properties`
- Modify: `backend/src/test/java/com/riskfix/RiskFixBackendApplicationTests.java`

**Interfaces:**
- Produces: compilable project with passing context-load test; H2 test datasource; MySQL prod config template.

- [ ] **Step 1: Replace bogus test dependencies in pom.xml**

Remove all three `spring-boot-starter-*-test` entries; replace with:
```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>test</scope>
</dependency>
```

- [ ] **Step 2: Add PDFBox and POI to pom.xml**

```xml
<dependency>
    <groupId>org.apache.pdfbox</groupId>
    <artifactId>pdfbox</artifactId>
    <version>3.0.3</version>
</dependency>
<dependency>
    <groupId>org.apache.poi</groupId>
    <artifactId>poi-ooxml</artifactId>
    <version>5.3.0</version>
</dependency>
```

- [ ] **Step 3: Write application.properties (gitignored) with MySQL config**

```properties
spring.application.name=RiskFixBackend
spring.datasource.url=jdbc:mysql://127.0.0.1:3308/riskfix_db?useSSL=false&allowPublicKeyRetrieval=true&serverTimezone=UTC
spring.datasource.username=root
spring.datasource.password=CHANGEME
spring.datasource.driver-class-name=com.mysql.cj.jdbc.Driver
spring.jpa.hibernate.ddl-auto=update
spring.jpa.show-sql=false
spring.jpa.properties.hibernate.dialect=org.hibernate.dialect.MySQLDialect
spring.servlet.multipart.max-file-size=10MB
spring.servlet.multipart.max-request-size=10MB
spring.jackson.serialization.write-dates-as-timestamps=false
riskfix.ai-service.url=http://localhost:8000
server.port=8080
```

- [ ] **Step 4: Write application.properties.example (committed)**

Same structure, password replaced with `YOUR_MYSQL_ROOT_PASSWORD`.

- [ ] **Step 5: Write test application.properties (H2 isolation)**

```properties
spring.datasource.url=jdbc:h2:mem:riskfix;DB_CLOSE_DELAY=-1;MODE=MySQL
spring.datasource.driver-class-name=org.h2.Driver
spring.datasource.username=sa
spring.datasource.password=
spring.jpa.hibernate.ddl-auto=create-drop
spring.jpa.database-platform=org.hibernate.dialect.H2Dialect
spring.jpa.show-sql=false
spring.servlet.multipart.max-file-size=10MB
spring.servlet.multipart.max-request-size=10MB
spring.jackson.serialization.write-dates-as-timestamps=false
riskfix.ai-service.url=http://localhost:8000
```

- [ ] **Step 6: Update RiskFixBackendApplicationTests to a no-op load test**

```java
@SpringBootTest
class RiskFixBackendApplicationTests {
    @Test
    void contextLoads() {}
}
```

- [ ] **Step 7: Compile and run**

Run: `mvn -f backend/pom.xml clean test -pl .`
Expected: BUILD SUCCESS, `contextLoads` PASSED

- [ ] **Step 8: Commit**

```bash
git add backend/pom.xml backend/src/main/resources/application.properties.example backend/src/test/resources/application.properties backend/src/test/java/com/riskfix/RiskFixBackendApplicationTests.java
git commit -m "chore(backend): fix test deps, add H2/PDFBox/POI, configure datasource"
```

---

## Task 2: Enums, entities, repositories

**Files:**
- Create: 5 enum files, 4 entity files, 4 repository files

**Interfaces:**
- Produces:
  - `DocumentStatus`, `FindingSeverity`, `FindingStatus`, `ControlStatus`, `EvidenceStatus` enums
  - `Document(id, filename, uploadedAt, status, pageCount, demoData)` entity
  - `Finding(id, code, title, description, severity, status, auditYear, controlCode, sourceDocument, demoData)` entity
  - `Control(id, code, name, status, lastReviewedAt, evidenceStatus, demoData)` entity
  - `Evidence(id, description, findingCode, status, demoData)` entity
  - `DocumentRepository`, `FindingRepository`, `ControlRepository`, `EvidenceRepository` JPA repositories

- [ ] **Step 1: Create enums**

Each is a simple Java enum in `com.riskfix.entity`:
- `DocumentStatus`: UPLOADED, PROCESSING, PROCESSED, FAILED
- `FindingSeverity`: LOW, MEDIUM, HIGH, CRITICAL
- `FindingStatus`: OPEN, IN_PROGRESS, REMEDIATED, VERIFIED
- `ControlStatus`: ACTIVE, NEEDS_REVIEW, FAILING
- `EvidenceStatus`: MISSING, PENDING_VERIFICATION, VERIFIED, OUTDATED

- [ ] **Step 2: Create Document entity**

`@Entity @Table(name="documents")`, Lombok `@Getter @Setter @Builder @NoArgsConstructor @AllArgsConstructor`:
- `@Id @GeneratedValue Long id`
- `String filename`
- `Instant uploadedAt` — `@Column(nullable=false)`
- `@Enumerated(EnumType.STRING) DocumentStatus status`
- `Integer pageCount`
- `boolean demoData`

- [ ] **Step 3: Create Finding entity**

`@Entity @Table(name="findings")`:
- `@Id @GeneratedValue Long id`
- `String code`
- `String title`
- `@Column(length=1000) String description`
- `@Enumerated(EnumType.STRING) FindingSeverity severity`
- `@Enumerated(EnumType.STRING) FindingStatus status`
- `Integer auditYear`
- `String controlCode`
- `@ManyToOne(fetch=FetchType.LAZY) @JoinColumn(name="source_document_id") Document sourceDocument`
- `boolean demoData`

- [ ] **Step 4: Create Control entity**

`@Entity @Table(name="controls")`:
- `@Id @GeneratedValue Long id`
- `String code`
- `String name`
- `@Enumerated(EnumType.STRING) ControlStatus status`
- `Instant lastReviewedAt`
- `@Enumerated(EnumType.STRING) EvidenceStatus evidenceStatus`
- `boolean demoData`

- [ ] **Step 5: Create Evidence entity**

`@Entity @Table(name="evidence")`:
- `@Id @GeneratedValue Long id`
- `String description`
- `String findingCode`
- `@Enumerated(EnumType.STRING) EvidenceStatus status`
- `boolean demoData`

- [ ] **Step 6: Create repositories (each `extends JpaRepository<T, Long>`)**

- `DocumentRepository` — add `findAllByOrderByUploadedAtDesc()`
- `FindingRepository` — add `findByCode(String code): Optional<Finding>`
- `ControlRepository` — add `findByCode(String code): Optional<Control>`
- `EvidenceRepository` — standard

- [ ] **Step 7: Compile**

Run: `mvn -f backend/pom.xml clean compile`
Expected: BUILD SUCCESS

- [ ] **Step 8: Commit**

```bash
git add backend/src/main/java/com/riskfix/entity/ backend/src/main/java/com/riskfix/repository/
git commit -m "feat(backend): add entities, enums, and JPA repositories"
```

---

## Task 3: DTOs, exception handling, CORS, RestClientConfig

**Files:**
- Create: all DTO files, exception files, CorsConfig, RestClientConfig

**Interfaces:**
- Produces:
  - `DocumentDto(id, filename, uploadedAt, status, pageCount, demoData)` — Java record
  - `FindingDto(id, code, title, description, severity, status, auditYear, controlCode, sourceDocumentId, demoData)` — Java record
  - `ControlDto(id, code, name, status, lastReviewedAt, evidenceStatus, demoData)` — Java record
  - `MemoryItemDto(id, text, type, createdAt, sourceDocument, tags)` — Java record (all fields nullable)
  - `ChatResponseDto(answer, usedMemory, memoriesUsed, records, latencyMs)` — Java record
  - `ChatRecordDto(type, id, label)` — Java record
  - `UploadResponseDto(documentId, filename, status, findingsExtracted)` — Java record
  - `HealthResponseDto(status, aiService, hindsight)` — Java record
  - `ChatRequest(question)` — Java record
  - `ErrorResponse(error, message, retryable)` — Java record
  - AI DTOs: `AiHealthResponse`, `AiExtractRequest/Response`, `AiRetainRequest/Response`, `AiAnswerRequest/Response`, `ExtractedFinding`, `ExtractedControl`, `ExtractedEvidence` — Lombok `@Data @NoArgsConstructor @AllArgsConstructor`
  - `GlobalExceptionHandler extends ResponseEntityExceptionHandler`
  - `CorsConfig implements WebMvcConfigurer`
  - `RestClientConfig` as `@Configuration` with `RestClient` bean

- [ ] **Step 1: Create public API DTOs as Java records**

Each field name must match the API contract exactly.

`DocumentDto`: `Long id, String filename, Instant uploadedAt, String status, Integer pageCount, boolean demoData`

`FindingDto`: `Long id, String code, String title, String description, String severity, String status, Integer auditYear, String controlCode, Long sourceDocumentId, boolean demoData`

`ControlDto`: `Long id, String code, String name, String status, Instant lastReviewedAt, String evidenceStatus, boolean demoData`

`MemoryItemDto`: `String id, String text, String type, Instant createdAt, String sourceDocument, List<String> tags`

`ChatRecordDto`: `String type, String id, String label`

`ChatResponseDto`: `String answer, boolean usedMemory, List<MemoryItemDto> memoriesUsed, List<ChatRecordDto> records, long latencyMs`

`UploadResponseDto`: `Long documentId, String filename, String status, int findingsExtracted`

`HealthResponseDto`: `String status, String aiService, String hindsight`

`ChatRequest`: `@NotBlank String question`

`ErrorResponse`: `String error, String message, boolean retryable`

- [ ] **Step 2: Create AI-layer DTOs with Lombok**

`AiExtractRequest`: `Long documentId, String filename, String text`
`ExtractedFinding`: `String code, String title, String description, String severity, String status, Integer auditYear, String controlCode`
`ExtractedControl`: `String code, String name, String status, String lastReviewedAt, String evidenceStatus`
`ExtractedEvidence`: `String description, String findingCode, String status`
`AiExtractResponse`: `List<ExtractedFinding> findings, List<ExtractedControl> controls, List<ExtractedEvidence> evidence`
`AiRetainRequest`: `Long documentId, String filename, List<ExtractedFinding> findings, List<ExtractedControl> controls, List<ExtractedEvidence> evidence`
`AiRetainResponse`: `int memoriesWritten, List<String> memoryIds`
`AiAnswerRequest`: `String question, AiAnswerRecords records`
`AiAnswerRecords` (inner/separate): `List<FindingDto> findings, List<ControlDto> controls`
`AiAnswerResponse`: `String answer, boolean usedMemory, List<MemoryItemDto> memoriesUsed, List<ChatRecordDto> records`
`AiHealthResponse`: `String status, Boolean geminiReachable, Boolean hindsightReachable, String bankId`

- [ ] **Step 3: Create custom exceptions**

`DocumentProcessingException(String errorCode, String message, boolean retryable)` extends `RuntimeException`
`UnsupportedFileTypeException(String message)` extends `RuntimeException`
`AiServiceException(String message, Throwable cause)` extends `RuntimeException`

- [ ] **Step 4: Create GlobalExceptionHandler**

`@RestControllerAdvice` class with handlers:
- `handleDocumentProcessingException` → HTTP 400, `ErrorResponse(e.errorCode, e.message, e.retryable)`
- `handleUnsupportedFileTypeException` → HTTP 400, `ErrorResponse("UNSUPPORTED_FILE_TYPE", e.message, false)`
- `handleMethodArgumentNotValid` → HTTP 400, `ErrorResponse("VALIDATION_ERROR", joined field errors, false)`
- `handleMaxUploadSizeExceededException` → HTTP 400, `ErrorResponse("FILE_TOO_LARGE", "Maximum upload size is 10 MB", false)`
- `handleAiServiceException` → HTTP 503, `ErrorResponse("AI_SERVICE_UNAVAILABLE", e.message, true)`
- fallback `handleException` → HTTP 500, `ErrorResponse("INTERNAL_ERROR", "An unexpected error occurred", true)` — no stack trace in body

- [ ] **Step 5: Create CorsConfig**

```java
@Configuration
public class CorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
                .allowedOrigins("http://localhost:5173")
                .allowedMethods("GET","POST","PUT","DELETE","OPTIONS")
                .allowedHeaders("*");
    }
}
```

- [ ] **Step 6: Create RestClientConfig**

```java
@Configuration
public class RestClientConfig {
    @Value("${riskfix.ai-service.url}")
    private String aiServiceUrl;

    @Bean
    public RestClient aiRestClient() {
        return RestClient.builder()
                .baseUrl(aiServiceUrl)
                .defaultHeader("Accept", "application/json")
                .defaultHeader("Content-Type", "application/json")
                .build();
    }
}
```

- [ ] **Step 7: Compile**

Run: `mvn -f backend/pom.xml clean compile`
Expected: BUILD SUCCESS

- [ ] **Step 8: Commit**

```bash
git add backend/src/main/java/com/riskfix/dto/ backend/src/main/java/com/riskfix/exception/ backend/src/main/java/com/riskfix/config/
git commit -m "feat(backend): add DTOs, exception handling, CORS, RestClient config"
```

---

## Task 4: Demo data seeder and read-only endpoints

**Files:**
- Create: `config/DataSeeder.java`, `service/FindingService.java`, `service/ControlService.java`, `service/DocumentService.java` (partial), all three read-only controllers
- Create: test `FindingServiceTest.java`, `FindingControllerTest.java`

**Interfaces:**
- Consumes: all entity, enum, repository, DTO types from Tasks 2 & 3
- Produces:
  - `FindingService.getAllFindings(): List<FindingDto>`
  - `ControlService.getAllControls(): List<ControlDto>`
  - `DocumentService.getAllDocuments(): List<DocumentDto>`
  - `GET /api/findings` → `List<FindingDto>`
  - `GET /api/controls` → `List<ControlDto>`
  - `GET /api/documents` → `List<DocumentDto>`

- [ ] **Step 1: Write failing test for FindingService**

```java
@ExtendWith(MockitoExtension.class)
class FindingServiceTest {
    @Mock FindingRepository repo;
    @InjectMocks FindingService service;

    @Test
    void getAllFindingsReturnsMappedDtos() {
        Finding f = Finding.builder().id(1L).code("FIND-001").title("Test")
            .severity(FindingSeverity.HIGH).status(FindingStatus.REMEDIATED)
            .auditYear(2024).controlCode("AC-01").demoData(true).build();
        when(repo.findAll()).thenReturn(List.of(f));
        List<FindingDto> result = service.getAllFindings();
        assertThat(result).hasSize(1);
        assertThat(result.get(0).code()).isEqualTo("FIND-001");
        assertThat(result.get(0).severity()).isEqualTo("HIGH");
    }
}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `mvn -f backend/pom.xml test -Dtest=FindingServiceTest`
Expected: FAIL — `FindingService` not found

- [ ] **Step 3: Implement FindingService, ControlService, DocumentService (read-only part)**

Each has an `@Service` class with repository injected via constructor. Add private `toDto` mapper methods:
- `FindingService.getAllFindings()` — `findingRepository.findAll()` mapped to `FindingDto` (enum values as `.name()` strings, `sourceDocumentId` from `finding.getSourceDocument() != null ? finding.getSourceDocument().getId() : null`)
- `ControlService.getAllControls()` — `controlRepository.findAll()` mapped to `ControlDto`
- `DocumentService.getAllDocuments()` — `documentRepository.findAllByOrderByUploadedAtDesc()` mapped to `DocumentDto`

- [ ] **Step 4: Run test to verify it passes**

Run: `mvn -f backend/pom.xml test -Dtest=FindingServiceTest`
Expected: PASS

- [ ] **Step 5: Implement read-only controllers**

```java
@RestController @RequestMapping("/api")
public class FindingController {
    private final FindingService findingService;
    // constructor injection
    @GetMapping("/findings")
    public List<FindingDto> getFindings() { return findingService.getAllFindings(); }
}
```

Same pattern for `ControlController` (`/api/controls`) and `DocumentController` (`/api/documents`).

- [ ] **Step 6: Write FindingControllerTest**

```java
@WebMvcTest(FindingController.class)
class FindingControllerTest {
    @Autowired MockMvc mvc;
    @MockitoBean FindingService findingService;

    @Test
    void getFindingsReturns200() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of(
            new FindingDto(1L,"FIND-001","Test title","desc","HIGH","REMEDIATED",2024,"AC-01",1L,true)
        ));
        mvc.perform(get("/api/findings"))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$[0].code").value("FIND-001"))
           .andExpect(jsonPath("$[0].severity").value("HIGH"));
    }
}
```

- [ ] **Step 7: Implement DataSeeder**

```java
@Component
@Profile("!test")
public class DataSeeder implements ApplicationRunner {
    // constructor-inject DocumentRepository, FindingRepository, ControlRepository
    @Override
    public void run(ApplicationArguments args) {
        if (findingRepository.count() > 0) return; // idempotent
        // create demo Document
        Document doc = Document.builder()
            .filename("nexora-audit-2024.pdf")
            .uploadedAt(Instant.parse("2026-12-17T10:00:00Z"))
            .status(DocumentStatus.PROCESSED)
            .pageCount(12)
            .demoData(true).build();
        doc = documentRepository.save(doc);
        // FIND-001: REMEDIATED, AC-01
        // FIND-002: IN_PROGRESS, BR-04
        // FIND-003: IN_PROGRESS, DR-02
        // Controls: AC-01 ACTIVE/VERIFIED, BR-04 ACTIVE/PENDING_VERIFICATION, DR-02 NEEDS_REVIEW/MISSING
        // All demoData=true, exact codes/titles from API contract
    }
}
```

Seed exact values:
- FIND-001 title: `"Inconsistent privileged access reviews"`, severity: HIGH, status: REMEDIATED, auditYear: 2024, controlCode: AC-01
- FIND-002 title: `"Missing backup restoration evidence"`, severity: HIGH, status: IN_PROGRESS, auditYear: 2024, controlCode: BR-04
- FIND-003 title: `"Incomplete data retention documentation"`, severity: MEDIUM, status: IN_PROGRESS, auditYear: 2024, controlCode: DR-02
- Control AC-01: name `"Privileged Access Review"`, status ACTIVE, evidenceStatus VERIFIED, lastReviewedAt `2026-10-01T00:00:00Z`
- Control BR-04: name `"Backup Restoration Testing"`, status ACTIVE, evidenceStatus PENDING_VERIFICATION, lastReviewedAt `2026-09-01T00:00:00Z`
- Control DR-02: name `"Data Retention Policy"`, status NEEDS_REVIEW, evidenceStatus MISSING, lastReviewedAt `2026-07-01T00:00:00Z`

- [ ] **Step 8: Run all tests**

Run: `mvn -f backend/pom.xml clean test`
Expected: BUILD SUCCESS

- [ ] **Step 9: Commit**

```bash
git add backend/src/main/java/com/riskfix/ backend/src/test/java/com/riskfix/
git commit -m "feat(backend): read-only endpoints, demo data seeder, service/controller tests"
```

---

## Task 5: AI service client (AiMemoryClient)

**Files:**
- Create: `client/AiMemoryClient.java`

**Interfaces:**
- Consumes: `RestClient` bean from `RestClientConfig`, all AI DTOs from Task 3
- Produces:
  - `AiMemoryClient.getHealth(): Optional<AiHealthResponse>`
  - `AiMemoryClient.extract(AiExtractRequest): Optional<AiExtractResponse>`
  - `AiMemoryClient.retain(AiRetainRequest): Optional<AiRetainResponse>`
  - `AiMemoryClient.answer(AiAnswerRequest): Optional<AiAnswerResponse>`
  - `AiMemoryClient.getRecentMemories(int limit): List<MemoryItemDto>`
  - `AiMemoryClient.searchMemories(String q): List<MemoryItemDto>`

- [ ] **Step 1: Implement AiMemoryClient**

`@Component` with `RestClient aiRestClient` injected via constructor. Set `connectTimeout(Duration.ofSeconds(5))` and `readTimeout(Duration.ofSeconds(20))` on builder (or catch `ResourceAccessException` at call site).

Each method wraps its RestClient call in try-catch for `Exception`:
- On success: `Optional.of(response)` or the list
- On failure: log a WARN with the endpoint and error message, return `Optional.empty()` or empty list

Methods:
```java
public Optional<AiHealthResponse> getHealth() {
    // GET /health
}
public Optional<AiExtractResponse> extract(AiExtractRequest req) {
    // POST /extract, body=req
}
public Optional<AiRetainResponse> retain(AiRetainRequest req) {
    // POST /retain, body=req
}
public Optional<AiAnswerResponse> answer(AiAnswerRequest req) {
    // POST /answer, body=req
}
public List<MemoryItemDto> getRecentMemories(int limit) {
    // GET /memory/recent?limit={limit}
}
public List<MemoryItemDto> searchMemories(String q) {
    // GET /memory/search?q={q}
}
```

RestClient call pattern for POST:
```java
restClient.post().uri("/extract")
    .contentType(MediaType.APPLICATION_JSON)
    .body(req)
    .retrieve()
    .body(AiExtractResponse.class)
```

- [ ] **Step 2: Compile**

Run: `mvn -f backend/pom.xml clean compile`
Expected: BUILD SUCCESS

- [ ] **Step 3: Commit**

```bash
git add backend/src/main/java/com/riskfix/client/
git commit -m "feat(backend): AI service client with timeout and graceful failure handling"
```

---

## Task 6: Text extraction and document upload pipeline

**Files:**
- Create: `service/TextExtractionService.java`
- Modify: `service/DocumentService.java` (add upload pipeline)
- Modify: `controller/DocumentController.java` (add POST upload endpoint)
- Create: test `TextExtractionServiceTest.java`, `DocumentControllerTest.java`

**Interfaces:**
- Consumes: `TextExtractionService`, `AiMemoryClient`, `DocumentRepository`, `FindingRepository`, `ControlRepository`, `EvidenceRepository`
- Produces:
  - `TextExtractionService.extractText(MultipartFile): String` — throws `UnsupportedFileTypeException` or `DocumentProcessingException("NO_TEXT_EXTRACTED", ...)`
  - `DocumentService.uploadDocument(MultipartFile): UploadResponseDto`
  - `POST /api/documents/upload` → `UploadResponseDto`

- [ ] **Step 1: Write failing tests**

```java
class TextExtractionServiceTest {
    TextExtractionService service = new TextExtractionService();

    @Test
    void rejectsUnsupportedType() {
        MockMultipartFile file = new MockMultipartFile("file","test.txt",
            "text/plain","hello".getBytes());
        assertThrows(UnsupportedFileTypeException.class, () -> service.extractText(file));
    }

    @Test
    void rejectsEmptyExtraction() {
        // minimal valid PDF bytes that extract to <200 chars
        // use a byte array with PDFBox minimal structure OR mock
        // For simplicity: mock a PDF where PDFBox extracts blank text
        // → test DocumentProcessingException with errorCode NO_TEXT_EXTRACTED
    }
}
```

```java
@WebMvcTest(DocumentController.class)
class DocumentControllerTest {
    @Autowired MockMvc mvc;
    @MockitoBean DocumentService documentService;

    @Test
    void uploadUnsupportedTypeReturns400() throws Exception {
        when(documentService.uploadDocument(any()))
            .thenThrow(new UnsupportedFileTypeException("Only PDF and DOCX supported"));
        mvc.perform(multipart("/api/documents/upload")
            .file(new MockMultipartFile("file","test.txt","text/plain","x".getBytes())))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.error").value("UNSUPPORTED_FILE_TYPE"));
    }

    @Test
    void uploadWhenAiDownReturns200() throws Exception {
        when(documentService.uploadDocument(any()))
            .thenReturn(new UploadResponseDto(1L,"test.pdf","UPLOADED",0));
        mvc.perform(multipart("/api/documents/upload")
            .file(new MockMultipartFile("file","test.pdf","application/pdf","fake".getBytes())))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.findingsExtracted").value(0));
    }

    @Test
    void uploadUnsupportedTypeReturns400() ...  // alias for review-focus test

    @Test
    void uploadScannedPdfReturns400() throws Exception {
        when(documentService.uploadDocument(any()))
            .thenThrow(new DocumentProcessingException("NO_TEXT_EXTRACTED","Text too short",false));
        // expect 400 with error=NO_TEXT_EXTRACTED
    }
}
```

- [ ] **Step 2: Implement TextExtractionService**

```java
@Service
public class TextExtractionService {
    private static final int MIN_TEXT_LENGTH = 200;

    public String extractText(MultipartFile file) {
        String filename = Objects.requireNonNull(file.getOriginalFilename()).toLowerCase();
        String text;
        if (filename.endsWith(".pdf")) {
            text = extractPdf(file);
        } else if (filename.endsWith(".docx")) {
            text = extractDocx(file);
        } else {
            throw new UnsupportedFileTypeException("Only PDF (.pdf) and Word (.docx) files are supported");
        }
        if (text.trim().length() < MIN_TEXT_LENGTH) {
            throw new DocumentProcessingException("NO_TEXT_EXTRACTED",
                "Extracted text is too short — the document may be scanned or empty", false);
        }
        return text;
    }
}
```

PDFBox 3.x extraction (use `Loader.loadPDF(file.getInputStream())`):
```java
private String extractPdf(MultipartFile file) {
    try (PDDocument doc = Loader.loadPDF(file.getInputStream())) {
        return new PDFTextStripper().getText(doc);
    } catch (IOException e) {
        throw new DocumentProcessingException("PDF_READ_ERROR", "Failed to read PDF: " + e.getMessage(), true);
    }
}
```

POI DOCX extraction:
```java
private String extractDocx(MultipartFile file) {
    try (XWPFDocument doc = new XWPFDocument(file.getInputStream())) {
        return new XWPFWordExtractor(doc).getText();
    } catch (IOException e) {
        throw new DocumentProcessingException("DOCX_READ_ERROR", "Failed to read DOCX: " + e.getMessage(), true);
    }
}
```

- [ ] **Step 3: Implement DocumentService.uploadDocument(MultipartFile)**

Upload pipeline:
1. `textExtractionService.extractText(file)` — may throw, let propagate
2. Create `Document` entity with `status=UPLOADED`, save → get `documentId`
3. Set `status=PROCESSING`, save
4. Call `aiMemoryClient.extract(new AiExtractRequest(doc.getId(), file.getOriginalFilename(), text))`
5. If AI returns empty: set `status=UPLOADED` (not PROCESSED), log WARN, return `UploadResponseDto(id, filename, "UPLOADED", 0)`
6. Validate extracted findings: keep only those where `code` is non-blank and `severity`/`status` are parseable to their enums (use try-catch on `Enum.valueOf`); log dropped items
7. Save valid findings with `demoData=false`, `sourceDocument=doc`; upsert matching Control if extracted control present
8. Call `aiMemoryClient.retain(retainReq)` — if fails, log WARN, do not throw
9. Set `doc.status=PROCESSED`, save
10. Return `UploadResponseDto(doc.getId(), filename, "PROCESSED", savedFindingCount)`

- [ ] **Step 4: Add upload endpoint to DocumentController**

```java
@PostMapping(value="/documents/upload", consumes=MediaType.MULTIPART_FORM_DATA_VALUE)
public ResponseEntity<UploadResponseDto> upload(@RequestParam("file") MultipartFile file) {
    return ResponseEntity.ok(documentService.uploadDocument(file));
}
```

- [ ] **Step 5: Run tests**

Run: `mvn -f backend/pom.xml clean test`
Expected: BUILD SUCCESS, all tests PASS

- [ ] **Step 6: Commit**

```bash
git add backend/src/main/java/com/riskfix/ backend/src/test/java/com/riskfix/
git commit -m "feat(backend): document upload pipeline — PDF/DOCX extraction, AI integration, graceful failure"
```

---

## Task 7: Chat, memory proxy, and health endpoints

**Files:**
- Create: `controller/ChatController.java`, `controller/MemoryController.java`, `controller/HealthController.java`
- Modify: `service/DocumentService.java` (or create `ChatService`) if needed
- Create: test `ChatControllerTest.java`

**Interfaces:**
- Consumes: `FindingService`, `ControlService`, `AiMemoryClient`
- Produces:
  - `POST /api/chat` → `ChatResponseDto`
  - `GET /api/memory/recent?limit=20` → `List<MemoryItemDto>`
  - `GET /api/memory/search?q=...` → `List<MemoryItemDto>`
  - `GET /api/health` → `HealthResponseDto`

- [ ] **Step 1: Write failing ChatController test**

```java
@WebMvcTest(ChatController.class)
class ChatControllerTest {
    @Autowired MockMvc mvc;
    @MockitoBean FindingService findingService;
    @MockitoBean ControlService controlService;
    @MockitoBean AiMemoryClient aiMemoryClient;

    @Test
    void chatReturnsAnswerWithMemories() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of());
        when(controlService.getAllControls()).thenReturn(List.of());
        MemoryItemDto mem = new MemoryItemDto("mem_001","FIND-001 test","experience",
            Instant.now(),"nexora.pdf",List.of("finding:FIND-001"));
        AiAnswerResponse aiResp = new AiAnswerResponse("Test answer",true,
            List.of(mem), List.of(new ChatRecordDto("FINDING","FIND-001","Test title")));
        when(aiMemoryClient.answer(any())).thenReturn(Optional.of(aiResp));

        mvc.perform(post("/api/chat")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"question\":\"test question\"}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.usedMemory").value(true))
            .andExpect(jsonPath("$.memoriesUsed[0].id").value("mem_001"));
    }

    @Test
    void memoriesUsedPassedThrough() throws Exception {
        // memoriesUsed list from AI must arrive unchanged, with all fields intact
        // see Review Focus item 4
    }
}
```

- [ ] **Step 2: Implement ChatController**

```java
@PostMapping("/chat")
public ChatResponseDto chat(@RequestBody @Valid ChatRequest req) {
    long start = System.currentTimeMillis();
    List<FindingDto> findings = findingService.getAllFindings();
    List<ControlDto> controls = controlService.getAllControls();
    AiAnswerRequest aiReq = new AiAnswerRequest(req.question(),
        new AiAnswerRecords(findings, controls));
    Optional<AiAnswerResponse> resp = aiMemoryClient.answer(aiReq);
    long latency = System.currentTimeMillis() - start;
    if (resp.isEmpty()) {
        return new ChatResponseDto("AI service is currently unavailable.", false,
            List.of(), List.of(), latency);
    }
    AiAnswerResponse r = resp.get();
    return new ChatResponseDto(r.answer(), r.usedMemory(),
        r.memoriesUsed() != null ? r.memoriesUsed() : List.of(),
        r.records() != null ? r.records() : List.of(), latency);
}
```

- [ ] **Step 3: Implement MemoryController**

```java
@GetMapping("/memory/recent")
public List<MemoryItemDto> recentMemories(@RequestParam(defaultValue="20") int limit) {
    return aiMemoryClient.getRecentMemories(limit);
}

@GetMapping("/memory/search")
public List<MemoryItemDto> searchMemories(@RequestParam String q) {
    return aiMemoryClient.searchMemories(q);
}
```

- [ ] **Step 4: Implement HealthController**

```java
@GetMapping("/health")
public HealthResponseDto health() {
    Optional<AiHealthResponse> ai = aiMemoryClient.getHealth();
    String aiStatus = ai.map(h -> "UP".equals(h.status()) ? "UP" : "DEGRADED").orElse("DOWN");
    String hindsightStatus = ai.map(h -> Boolean.TRUE.equals(h.hindsightReachable()) ? "UP" : "DOWN").orElse("UNKNOWN");
    return new HealthResponseDto("UP", aiStatus, hindsightStatus);
}
```

- [ ] **Step 5: Run all tests**

Run: `mvn -f backend/pom.xml clean test`
Expected: BUILD SUCCESS, all tests PASS

- [ ] **Step 6: Commit**

```bash
git add backend/src/main/java/com/riskfix/ backend/src/test/java/com/riskfix/
git commit -m "feat(backend): chat endpoint, memory proxy, health endpoint"
```

---

## Task 8: Final verification and README

**Files:**
- Create: `backend/README.md`

**Interfaces:**
- Produces: clean `mvn test` and `mvn package -DskipTests`

- [ ] **Step 1: Run full test suite**

Run: `mvn -f backend/pom.xml clean test`
Expected: BUILD SUCCESS; report exact number of tests run and passed.

- [ ] **Step 2: Run package build**

Run: `mvn -f backend/pom.xml -DskipTests package`
Expected: BUILD SUCCESS; JAR produced in `target/`.

- [ ] **Step 3: Write backend/README.md**

Cover:
- Prerequisites: Java 21, Maven 3.9+, MySQL 8.4 at port 3308
- Setup: copy `application.properties.example` → `application.properties`, set DB credentials
- Run: `mvn spring-boot:run -f backend/pom.xml`
- Test: `mvn test -f backend/pom.xml`
- Required env vars / properties table
- Startup order (AI service first, then backend, then frontend)
- Note: tests run with H2, no MySQL needed

- [ ] **Step 4: Final commit**

```bash
git add backend/README.md
git commit -m "docs(backend): add setup and run instructions"
```
