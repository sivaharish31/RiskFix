package com.riskfix.dto;

import com.riskfix.dto.MemoryItemDto;

import java.util.List;

public record ReadinessDto(
        Integer targetYear,
        String summary,
        List<ReadinessControlDto> controls,
        List<MemoryItemDto> basedOn,
        String generatedAt
) {}
