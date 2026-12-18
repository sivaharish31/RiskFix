package com.riskfix.dto;

public record UploadResponseDto(
        Long documentId,
        String filename,
        String status,
        int findingsExtracted
) {}
