package com.riskfix.service;

import com.riskfix.exception.DocumentProcessingException;
import com.riskfix.exception.UnsupportedFileTypeException;
import org.apache.pdfbox.Loader;
import org.apache.pdfbox.io.RandomAccessReadBuffer;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.text.PDFTextStripper;
import org.apache.poi.xwpf.extractor.XWPFWordExtractor;
import org.apache.poi.xwpf.usermodel.XWPFDocument;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.util.Objects;

@Service
public class TextExtractionService {

    private static final int MIN_TEXT_LENGTH = 200;

    public String extractText(MultipartFile file) {
        String filename = Objects.requireNonNull(file.getOriginalFilename(), "Filename must not be null")
                .toLowerCase();
        String text;
        if (filename.endsWith(".pdf")) {
            text = extractPdf(file);
        } else if (filename.endsWith(".docx")) {
            text = extractDocx(file);
        } else {
            throw new UnsupportedFileTypeException("Only PDF (.pdf) and Word (.docx) files are supported");
        }
        if (text.trim().length() < MIN_TEXT_LENGTH) {
            throw new DocumentProcessingException(
                    "NO_TEXT_EXTRACTED",
                    "Extracted text is too short — the document may be scanned or empty",
                    false
            );
        }
        return text;
    }

    private String extractPdf(MultipartFile file) {
        try (PDDocument doc = Loader.loadPDF(new RandomAccessReadBuffer(file.getInputStream()))) {
            return new PDFTextStripper().getText(doc);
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
                return 0;
            }
        }
        return 0;
    }
}
