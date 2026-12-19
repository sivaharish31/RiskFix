package com.riskfix.controller;

import com.riskfix.client.AiMemoryClient;
import com.riskfix.dto.ai.AiReadinessControl;
import com.riskfix.dto.ai.AiReadinessResponse;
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

@WebMvcTest(ReadinessController.class)
class ReadinessControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    AiMemoryClient aiMemoryClient;

    @MockitoBean
    ControlRepository controlRepository;

    @Test
    void readinessEnrichesControlName() throws Exception {
        AiReadinessControl ctrl = new AiReadinessControl(
                "BR-04", null, "HIGH", "Rationale.", "Gap.", true);
        AiReadinessResponse aiResp = new AiReadinessResponse(
                2027, "Three controls at risk.", List.of(ctrl), List.of(), "2026-12-18T09:00:00Z");
        when(aiMemoryClient.getReadiness(2027)).thenReturn(Optional.of(aiResp));
        when(controlRepository.findByCode("BR-04")).thenReturn(
                Optional.of(Control.builder().code("BR-04").name("Backup Restoration Testing")
                        .status(ControlStatus.ACTIVE).evidenceStatus(EvidenceStatus.PENDING_VERIFICATION)
                        .build()));

        mvc.perform(get("/api/readiness?targetYear=2027"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.generatedAt").value("2026-12-18T09:00:00Z"))
                .andExpect(jsonPath("$.targetYear").value(2027))
                .andExpect(jsonPath("$.controls[0].controlName").value("Backup Restoration Testing"))
                .andExpect(jsonPath("$.controls[0].predictedRecurrence").value(true));
    }

    @Test
    void readinessDefaultsTargetYearTo2027() throws Exception {
        when(aiMemoryClient.getReadiness(2027)).thenReturn(
                Optional.of(new AiReadinessResponse(2027, "summary", List.of(), List.of(), "2026-12-18T09:00:00Z")));

        mvc.perform(get("/api/readiness"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.targetYear").value(2027));
    }

    @Test
    void readinessWhenAiDownReturnsGeneratedAtNull() throws Exception {
        when(aiMemoryClient.getReadiness(anyInt())).thenReturn(Optional.empty());

        mvc.perform(get("/api/readiness"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.generatedAt").value(org.hamcrest.Matchers.nullValue()))
                .andExpect(jsonPath("$.controls").isArray())
                .andExpect(jsonPath("$.controls").isEmpty());
    }
}
