package com.riskfix.dto;

import java.time.Instant;
import java.util.List;

public record MemoryItemDto(
        String id,
        String text,
        String type,
        Instant createdAt,
        String sourceDocument,
        List<String> tags
) {}
