package com.riskfix.dto;

import java.util.List;

public record ChatResponseDto(
        String answer,
        boolean usedMemory,
        List<MemoryItemDto> memoriesUsed,
        List<ChatRecordDto> records,
        long latencyMs
) {}
