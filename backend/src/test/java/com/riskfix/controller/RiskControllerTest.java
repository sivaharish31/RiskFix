package com.riskfix.controller;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.ai.AiAtRiskEntry;
import com.riskfix.dto.ai.AiRiskRemediationResponse;
import com.riskfix.entity.Control;
import com.riskfix.entity.ControlStatus;
import com.riskfix.entity.EvidenceStatus;
import com.riskfix.repository.ControlRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.util.List;
import java.util.Optional;

import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(RiskController.class)
class RiskControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    AiMemoryClient aiMemoryClient;

    @MockitoBean
    ControlRepository controlRepository;

    @Test
    void remediationRiskEnrichesControlName() throws Exception {
        AiAtRiskEntry entry = new AiAtRiskEntry(
                "FIND-002", "BR-04", null, "IN_PROGRESS", "PENDING_VERIFICATION",
                null, null, "HIGH", "Reason text.", "FIND-007");
        AiRiskRemediationResponse aiResp = new AiRiskRemediationResponse(
                "2026-12-18T08:45:35Z", 12, List.of(entry));
        when(aiMemoryClient.getRemediationRisk(12)).thenReturn(Optional.of(aiResp));
        when(controlRepository.findByCode("BR-04")).thenReturn(
                Optional.of(Control.builder().code("BR-04").name("Backup Restoration Testing")
                        .status(ControlStatus.ACTIVE).evidenceStatus(EvidenceStatus.PENDING_VERIFICATION)
                        .build()));

        mvc.perform(get("/api/risk/remediation"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.generatedAt").value("2026-12-18T08:45:35Z"))
                .andExpect(jsonPath("$.staleAfterMonths").value(12))
                .andExpect(jsonPath("$.atRisk[0].controlName").value("Backup Restoration Testing"))
                .andExpect(jsonPath("$.atRisk[0].findingCode").value("FIND-002"))
                .andExpect(jsonPath("$.atRisk[0].recurredAs").value("FIND-007"));
    }

    @Test
    void remediationRiskWhenAiDownReturnsGeneratedAtNull() throws Exception {
        when(aiMemoryClient.getRemediationRisk(anyInt())).thenReturn(Optional.empty());

        mvc.perform(get("/api/risk/remediation"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.generatedAt").value(org.hamcrest.Matchers.nullValue()))
                .andExpect(jsonPath("$.atRisk").isArray())
                .andExpect(jsonPath("$.atRisk").isEmpty());
    }

    @Test
    void remediationRiskFallsBackToAiControlNameWhenNotInDb() throws Exception {
        AiAtRiskEntry entry = new AiAtRiskEntry(
                "FIND-005", "XX-99", "AI-provided name", "OPEN", "MISSING",
                null, null, "LOW", "Reason.", null);
        when(aiMemoryClient.getRemediationRisk(anyInt())).thenReturn(
                Optional.of(new AiRiskRemediationResponse("2026-12-18T08:45:35Z", 12, List.of(entry))));
        when(controlRepository.findByCode("XX-99")).thenReturn(Optional.empty());

        mvc.perform(get("/api/risk/remediation"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.atRisk[0].controlName").value("AI-provided name"));
    }
}
