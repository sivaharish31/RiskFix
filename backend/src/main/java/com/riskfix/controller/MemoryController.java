package com.riskfix.controller;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.MemoryItemDto;
import com.riskfix.dto.MemoryModelDto;
import com.riskfix.dto.MemoryModelTimelineEntryDto;
import com.riskfix.dto.ai.AiMemoryModelResponse;
import com.riskfix.dto.ai.AiMemoryModelTimelineEntry;
import org.springframework.web.bind.annotation.*;

import java.util.Collections;
import java.util.List;

@RestController
@RequestMapping("/api/memory")
public class MemoryController {

    private final AiMemoryClient aiMemoryClient;

    public MemoryController(AiMemoryClient aiMemoryClient) {
        this.aiMemoryClient = aiMemoryClient;
    }

    @GetMapping("/recent")
    public List<MemoryItemDto> recentMemories(
            @RequestParam(defaultValue = "20") int limit) {
        return aiMemoryClient.getRecentMemories(limit);
    }

    @GetMapping("/search")
    public List<MemoryItemDto> searchMemories(@RequestParam String q) {
        return aiMemoryClient.searchMemories(q);
    }

    @GetMapping("/model")
    public MemoryModelDto mentalModel() {
        return aiMemoryClient.getMentalModel()
                .map(this::toDto)
                .orElse(emptyModelDto());
    }

    @PostMapping("/model/refresh")
    public MemoryModelDto refreshMentalModel() {
        return aiMemoryClient.refreshMentalModel()
                .map(this::toDto)
                .orElse(emptyModelDto());
    }

    @GetMapping("/model/timeline")
    public List<MemoryModelTimelineEntryDto> mentalModelTimeline() {
        return aiMemoryClient.getMentalModelTimeline()
                .map(entries -> entries.stream().map(this::toTimelineDto).toList())
                .orElse(Collections.emptyList());
    }

    private MemoryModelDto toDto(AiMemoryModelResponse ai) {
        return new MemoryModelDto(
                ai.getId(), ai.getName(), ai.getSourceQuery(),
                ai.getContent(), ai.getContentFormat(), ai.getIsStale(),
                ai.getLastRefreshedAt(), ai.getCreatedAt(),
                ai.getStatus(), ai.getOperationId());
    }

    private MemoryModelDto emptyModelDto() {
        return new MemoryModelDto(null, null, null, null, null, null, null, null, null, null);
    }

    private MemoryModelTimelineEntryDto toTimelineDto(AiMemoryModelTimelineEntry e) {
        return new MemoryModelTimelineEntryDto(
                e.getSnapshotId(), e.getCapturedAt(), e.getAfterDocument(),
                e.getContent(), e.getContentFormat());
    }
}
