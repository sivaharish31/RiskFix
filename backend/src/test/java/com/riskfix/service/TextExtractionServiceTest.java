package com.riskfix.service;

import com.riskfix.exception.DocumentProcessingException;
import com.riskfix.exception.UnsupportedFileTypeException;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.pdmodel.PDPage;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockMultipartFile;

import java.io.ByteArrayOutputStream;
import java.io.IOException;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class TextExtractionServiceTest {

    private final TextExtractionService service = new TextExtractionService();

    @Test
    void rejectsUnsupportedFileType() {
        MockMultipartFile file = new MockMultipartFile(
                "file", "test.txt", "text/plain", "hello world".getBytes());

        assertThatThrownBy(() -> service.extractText(file))
                .isInstanceOf(UnsupportedFileTypeException.class)
                .hasMessageContaining("PDF");
    }

    @Test
    void rejectsXlsxFileType() {
        MockMultipartFile file = new MockMultipartFile(
                "file", "data.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                new byte[]{0x50, 0x4B, 0x03, 0x04});

        assertThatThrownBy(() -> service.extractText(file))
                .isInstanceOf(UnsupportedFileTypeException.class);
    }

    @Test
    void rejectsInvalidPdfContent() {
        MockMultipartFile file = new MockMultipartFile(
                "file", "test.pdf", "application/pdf", "not a real pdf".getBytes());

        assertThatThrownBy(() -> service.extractText(file))
                .isInstanceOf(DocumentProcessingException.class);
    }

    @Test
    void rejectsDocxWithTooShortText() {
        // A minimal valid DOCX but with very little text would throw NO_TEXT_EXTRACTED.
        // Here we test with invalid DOCX bytes which triggers read error (also acceptable).
        MockMultipartFile file = new MockMultipartFile(
                "file", "empty.docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "not a real docx".getBytes());

        assertThatThrownBy(() -> service.extractText(file))
                .isInstanceOf(DocumentProcessingException.class);
    }

    @Test
    void pdfPageCountReturnsCorrectCount() throws IOException {
        // Build a 2-page PDF in memory
        ByteArrayOutputStream baos = new ByteArrayOutputStream();
        try (PDDocument doc = new PDDocument()) {
            doc.addPage(new PDPage());
            doc.addPage(new PDPage());
            doc.save(baos);
        }
        MockMultipartFile file = new MockMultipartFile(
                "file", "test.pdf", "application/pdf", baos.toByteArray());

        int count = service.extractPageCount(file);

        assertThat(count).isEqualTo(2);
    }

    @Test
    void docxPageCountReturnsZero() {
        MockMultipartFile file = new MockMultipartFile(
                "file", "test.docx",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "not real docx".getBytes());

        int count = service.extractPageCount(file);

        assertThat(count).isEqualTo(0);
    }

    @Test
    void unknownExtensionPageCountReturnsZero() {
        MockMultipartFile file = new MockMultipartFile(
                "file", "test.txt", "text/plain", "hello".getBytes());

        int count = service.extractPageCount(file);

        assertThat(count).isEqualTo(0);
    }
}
