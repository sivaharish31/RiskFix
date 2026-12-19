package com.riskfix.controller;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.RecurringFindingDto;
import com.riskfix.dto.RecurringResponseDto;
import com.riskfix.dto.ai.AiRecurringFinding;
import com.riskfix.repository.ControlRepository;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.time.Instant;
import java.util.List;
import java.util.Optional;

@RestController
@RequestMapping("/api/patterns")
public class PatternController {

    private final AiMemoryClient aiMemoryClient;
    private final ControlRepository controlRepository;

    public PatternController(AiMemoryClient aiMemoryClient, ControlRepository controlRepository) {
        this.aiMemoryClient = aiMemoryClient;
        this.controlRepository = controlRepository;
    }

    @GetMapping("/recurring")
    public RecurringResponseDto recurringPatterns() {
        return aiMemoryClient.getRecurringPatterns()
                .map(aiResp -> {
                    List<RecurringFindingDto> enriched = (aiResp.getPatterns() != null
                            ? aiResp.getPatterns() : List.<AiRecurringFinding>of()).stream()
                            .map(this::toDto)
                            .toList();
                    return new RecurringResponseDto(
                            enriched,
                            aiResp.getAuditYearsCovered() != null ? aiResp.getAuditYearsCovered() : List.of(),
                            aiResp.getControlsWithFindings() != null ? aiResp.getControlsWithFindings() : 0,
                            Instant.now().toString()
                    );
                })
                .orElse(new RecurringResponseDto(List.of(), List.of(), 0, null));
    }

    private RecurringFindingDto toDto(AiRecurringFinding ai) {
        String controlName = controlRepository.findByCode(ai.getControlCode())
                .map(c -> c.getName())
                .orElse(ai.getControlName());
        return new RecurringFindingDto(
                ai.getControlCode(),
                controlName,
                ai.getAuditYears(),
                ai.getFindingCodes(),
                ai.getOccurrences(),
                ai.getSeverityTrend(),
                ai.getLatestEvidenceStatus(),
                ai.getSummary(),
                ai.getSupportingMemories() != null ? ai.getSupportingMemories() : List.of()
        );
    }
}
