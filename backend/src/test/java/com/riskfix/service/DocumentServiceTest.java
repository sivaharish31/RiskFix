package com.riskfix.service;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.UploadResponseDto;
import com.riskfix.dto.ai.AiExtractResponse;
import com.riskfix.dto.ai.AiRetainResponse;
import com.riskfix.dto.ai.ExtractedControl;
import com.riskfix.dto.ai.ExtractedFinding;
import com.riskfix.entity.Document;
import com.riskfix.entity.DocumentStatus;
import com.riskfix.repository.ControlRepository;
import com.riskfix.repository.DocumentRepository;
import com.riskfix.repository.EvidenceRepository;
import com.riskfix.repository.FindingRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.mock.web.MockMultipartFile;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class DocumentServiceTest {

    @Mock DocumentRepository documentRepository;
    @Mock FindingRepository findingRepository;
    @Mock ControlRepository controlRepository;
    @Mock EvidenceRepository evidenceRepository;
    @Mock TextExtractionService textExtractionService;
    @Mock AiMemoryClient aiMemoryClient;

    @InjectMocks DocumentService documentService;

    private Document savedDoc() {
        Document doc = Document.builder().id(1L).filename("test.pdf")
                .uploadedAt(Instant.now()).status(DocumentStatus.UPLOADED).demoData(false).build();
        when(documentRepository.save(any())).thenReturn(doc);
        return doc;
    }

    @Test
    void invalidAiSeverityDropped() {
        savedDoc();
        when(textExtractionService.extractText(any())).thenReturn("x".repeat(300));

        ExtractedFinding bad = new ExtractedFinding("FIND-999", "Title", "Desc",
                "SUPER_BAD_SEVERITY", "OPEN", 2024, "AC-01");
        AiExtractResponse aiResp = new AiExtractResponse(List.of(bad), List.of(), List.of());
        when(aiMemoryClient.extract(any())).thenReturn(Optional.of(aiResp));
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(0, List.of())));

        MockMultipartFile file = new MockMultipartFile("file", "test.pdf", "application/pdf", new byte[0]);
        UploadResponseDto result = documentService.uploadDocument(file);

        assertThat(result.findingsExtracted()).isZero();
        verify(findingRepository, never()).save(any());
    }

    @Test
    void controlWithNullNameIsDroppedGracefully() {
        savedDoc();
        when(textExtractionService.extractText(any())).thenReturn("x".repeat(300));

        ExtractedControl nullNameControl = new ExtractedControl("AC-01", null, "ACTIVE", null, "VERIFIED");
        AiExtractResponse aiResp = new AiExtractResponse(List.of(), List.of(nullNameControl), List.of());
        when(aiMemoryClient.extract(any())).thenReturn(Optional.of(aiResp));
        when(aiMemoryClient.retain(any())).thenReturn(Optional.of(new AiRetainResponse(0, List.of())));

        MockMultipartFile file = new MockMultipartFile("file", "test.pdf", "application/pdf", new byte[0]);
        UploadResponseDto result = documentService.uploadDocument(file);

        assertThat(result.status()).isEqualTo("PROCESSED");
        verify(controlRepository, never()).save(any());
    }
}
