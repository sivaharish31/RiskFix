package com.riskfix.service;

import com.riskfix.dto.DocumentDto;
import com.riskfix.dto.UploadResponseDto;
import com.riskfix.entity.Document;
import com.riskfix.repository.DocumentRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import java.util.List;

@Service
public class DocumentService {

    private static final Logger log = LoggerFactory.getLogger(DocumentService.class);

    private final DocumentRepository documentRepository;
    private final TextExtractionService textExtractionService;

    public DocumentService(DocumentRepository documentRepository,
                           TextExtractionService textExtractionService) {
        this.documentRepository = documentRepository;
        this.textExtractionService = textExtractionService;
    }

    public List<DocumentDto> getAllDocuments() {
        return documentRepository.findAllByOrderByUploadedAtDesc().stream()
                .map(this::toDto)
                .toList();
    }

    private DocumentDto toDto(Document d) {
        return new DocumentDto(
                d.getId(),
                d.getFilename(),
                d.getUploadedAt(),
                d.getStatus() != null ? d.getStatus().name() : null,
                d.getPageCount(),
                d.isDemoData()
        );
    }

    public UploadResponseDto uploadDocument(MultipartFile file) {
        throw new UnsupportedOperationException("Upload pipeline not yet implemented");
    }
}
