package com.riskfix.controller;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.AtRiskEntryDto;
import com.riskfix.dto.RiskRemediationDto;
import com.riskfix.dto.ai.AiAtRiskEntry;
import com.riskfix.entity.Control;
import com.riskfix.repository.ControlRepository;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api/risk")
public class RiskController {

    private final AiMemoryClient aiMemoryClient;
    private final ControlRepository controlRepository;

    public RiskController(AiMemoryClient aiMemoryClient, ControlRepository controlRepository) {
        this.aiMemoryClient = aiMemoryClient;
        this.controlRepository = controlRepository;
    }

    @GetMapping("/remediation")
    public RiskRemediationDto remediationRisk(
            @RequestParam(defaultValue = "12") int staleAfterMonths) {
        return aiMemoryClient.getRemediationRisk(staleAfterMonths)
                .map(ai -> new RiskRemediationDto(
                        ai.getGeneratedAt(),
                        ai.getStaleAfterMonths(),
                        (ai.getAtRisk() != null ? ai.getAtRisk() : List.<AiAtRiskEntry>of())
                                .stream().map(this::enrich).toList()))
                .orElse(new RiskRemediationDto(null, null, List.of()));
    }

    private AtRiskEntryDto enrich(AiAtRiskEntry e) {
        String controlName = controlRepository.findByCode(e.getControlCode())
                .map(Control::getName)
                .orElse(e.getControlName());
        return new AtRiskEntryDto(
                e.getFindingCode(), e.getControlCode(), controlName,
                e.getClaimedStatus(), e.getEvidenceStatus(), e.getLastVerifiedAt(),
                e.getMonthsSinceVerified(), e.getRiskLevel(), e.getReason(), e.getRecurredAs());
    }
}
