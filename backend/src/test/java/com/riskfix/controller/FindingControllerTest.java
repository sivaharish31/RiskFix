package com.riskfix.controller;

import com.riskfix.dto.FindingDto;
import com.riskfix.service.FindingService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.util.List;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(FindingController.class)
class FindingControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    FindingService findingService;

    @Test
    void getFindingsReturns200WithFindings() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of(
                new FindingDto(1L, "FIND-001", "Inconsistent privileged access reviews",
                        "Description", "HIGH", "REMEDIATED", 2024, "AC-01", 1L, true)
        ));

        mvc.perform(get("/api/findings"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$[0].code").value("FIND-001"))
                .andExpect(jsonPath("$[0].severity").value("HIGH"))
                .andExpect(jsonPath("$[0].status").value("REMEDIATED"))
                .andExpect(jsonPath("$[0].demoData").value(true));
    }

    @Test
    void getFindingsReturnsEmptyList() throws Exception {
        when(findingService.getAllFindings()).thenReturn(List.of());

        mvc.perform(get("/api/findings"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$").isArray())
                .andExpect(jsonPath("$").isEmpty());
    }
}
