package com.riskfix.dto;

public record MemoryModelTimelineEntryDto(
        String snapshotId,
        String capturedAt,
        String afterDocument,
        String content,
        String contentFormat
) {}
