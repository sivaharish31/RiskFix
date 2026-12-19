package com.riskfix.service;

import com.riskfix.exception.DocumentProcessingException;
import com.riskfix.exception.UnsupportedFileTypeException;
import org.apache.pdfbox.Loader;
import org.apache.pdfbox.io.RandomAccessReadBuffer;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.text.PDFTextStripper;
import org.apache.poi.xwpf.extractor.XWPFWordExtractor;
import org.apache.poi.xwpf.usermodel.XWPFDocument;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.util.Objects;

@Service
public class TextExtractionService {

    private static final Logger log = LoggerFactory.getLogger(TextExtractionService.class);
    private static final int MIN_TEXT_LENGTH = 200;

    public record ExtractionResult(String text, int pageCount) {}

    public String extractText(MultipartFile file) {
        return extractTextAndPageCount(file).text();
    }

    public ExtractionResult extractTextAndPageCount(MultipartFile file) {
        String filename = Objects.requireNonNull(file.getOriginalFilename(), "Filename must not be null")
                .toLowerCase();
        ExtractionResult result;
        if (filename.endsWith(".pdf")) {
            result = extractPdf(file);
        } else if (filename.endsWith(".docx")) {
            result = new ExtractionResult(extractDocx(file), 0);
        } else {
            throw new UnsupportedFileTypeException("Only PDF (.pdf) and Word (.docx) files are supported");
        }
        if (result.text().trim().length() < MIN_TEXT_LENGTH) {
            throw new DocumentProcessingException(
                    "NO_TEXT_EXTRACTED",
                    "Extracted text is too short — the document may be scanned or empty",
                    false
            );
        }
        return result;
    }

    private ExtractionResult extractPdf(MultipartFile file) {
        try (PDDocument doc = Loader.loadPDF(new RandomAccessReadBuffer(file.getInputStream()))) {
            String text = new PDFTextStripper().getText(doc);
            return new ExtractionResult(text, doc.getNumberOfPages());
        } catch (IOException e) {
            throw new DocumentProcessingException(
                    "PDF_READ_ERROR",
                    "Failed to read PDF: " + e.getMessage(),
                    true
            );
        }
    }

    private String extractDocx(MultipartFile file) {
        try (XWPFDocument doc = new XWPFDocument(file.getInputStream());
             XWPFWordExtractor extractor = new XWPFWordExtractor(doc)) {
            return extractor.getText();
        } catch (Exception e) {
            throw new DocumentProcessingException(
                    "DOCX_READ_ERROR",
                    "Failed to read DOCX: " + e.getMessage(),
                    true
            );
        }
    }

    public int extractPageCount(MultipartFile file) {
        String filename = file.getOriginalFilename() != null
                ? file.getOriginalFilename().toLowerCase() : "";
        if (filename.endsWith(".pdf")) {
            try (PDDocument doc = Loader.loadPDF(new RandomAccessReadBuffer(file.getInputStream()))) {
                return doc.getNumberOfPages();
            } catch (IOException e) {
                log.warn("Could not read page count from {}: {}", filename, e.getMessage());
                return 0;
            }
        }
        return 0;
    }
}
