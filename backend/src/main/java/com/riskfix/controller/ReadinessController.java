package com.riskfix.controller;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.ReadinessControlDto;
import com.riskfix.dto.ReadinessDto;
import com.riskfix.dto.ai.AiReadinessControl;
import com.riskfix.entity.Control;
import com.riskfix.repository.ControlRepository;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api")
public class ReadinessController {

    private final AiMemoryClient aiMemoryClient;
    private final ControlRepository controlRepository;

    public ReadinessController(AiMemoryClient aiMemoryClient, ControlRepository controlRepository) {
        this.aiMemoryClient = aiMemoryClient;
        this.controlRepository = controlRepository;
    }

    @GetMapping("/readiness")
    public ReadinessDto readiness(@RequestParam(defaultValue = "2027") int targetYear) {
        return aiMemoryClient.getReadiness(targetYear)
                .map(ai -> new ReadinessDto(
                        ai.getTargetYear(),
                        ai.getSummary(),
                        (ai.getControls() != null ? ai.getControls() : List.<AiReadinessControl>of())
                                .stream().map(this::enrich).toList(),
                        ai.getBasedOn() != null ? ai.getBasedOn() : List.of(),
                        ai.getGeneratedAt()))
                .orElse(new ReadinessDto(targetYear, "", List.of(), List.of(), null));
    }

    private ReadinessControlDto enrich(AiReadinessControl c) {
        String controlName = controlRepository.findByCode(c.getControlCode())
                .map(Control::getName)
                .orElse(c.getControlName());
        return new ReadinessControlDto(
                c.getControlCode(), controlName, c.getRiskLevel(),
                c.getRationale(), c.getEvidenceGap(), c.getPredictedRecurrence());
    }
}
