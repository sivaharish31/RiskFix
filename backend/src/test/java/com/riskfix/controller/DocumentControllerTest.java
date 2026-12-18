package com.riskfix.controller;

import com.riskfix.dto.UploadResponseDto;
import com.riskfix.exception.DocumentProcessingException;
import com.riskfix.exception.UnsupportedFileTypeException;
import com.riskfix.service.DocumentService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(DocumentController.class)
class DocumentControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    DocumentService documentService;

    @Test
    void uploadUnsupportedTypeReturns400() throws Exception {
        when(documentService.uploadDocument(any()))
                .thenThrow(new UnsupportedFileTypeException("Only PDF (.pdf) and Word (.docx) files are supported"));

        mvc.perform(multipart("/api/documents/upload")
                        .file(new MockMultipartFile("file", "test.txt", "text/plain", "content".getBytes())))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.error").value("UNSUPPORTED_FILE_TYPE"));
    }

    @Test
    void uploadScannedPdfReturns400() throws Exception {
        when(documentService.uploadDocument(any()))
                .thenThrow(new DocumentProcessingException("NO_TEXT_EXTRACTED",
                        "Extracted text is too short", false));

        mvc.perform(multipart("/api/documents/upload")
                        .file(new MockMultipartFile("file", "scan.pdf", "application/pdf", new byte[]{0x25, 0x50, 0x44, 0x46})))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.error").value("NO_TEXT_EXTRACTED"))
                .andExpect(jsonPath("$.retryable").value(false));
    }

    @Test
    void uploadWhenAiDownReturns200WithZeroFindings() throws Exception {
        when(documentService.uploadDocument(any()))
                .thenReturn(new UploadResponseDto(1L, "test.pdf", "UPLOADED", 0));

        mvc.perform(multipart("/api/documents/upload")
                        .file(new MockMultipartFile("file", "test.pdf", "application/pdf", "fake".getBytes())))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.documentId").value(1))
                .andExpect(jsonPath("$.findingsExtracted").value(0))
                .andExpect(jsonPath("$.status").value("UPLOADED"));
    }

    @Test
    void uploadSuccessReturns200WithFindingCount() throws Exception {
        when(documentService.uploadDocument(any()))
                .thenReturn(new UploadResponseDto(2L, "audit.pdf", "PROCESSED", 3));

        mvc.perform(multipart("/api/documents/upload")
                        .file(new MockMultipartFile("file", "audit.pdf", "application/pdf", "fake".getBytes())))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.findingsExtracted").value(3))
                .andExpect(jsonPath("$.status").value("PROCESSED"));
    }
}
