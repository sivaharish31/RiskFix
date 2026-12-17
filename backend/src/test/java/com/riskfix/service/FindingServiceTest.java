package com.riskfix.service;

import com.riskfix.dto.FindingDto;
import com.riskfix.entity.Document;
import com.riskfix.entity.Finding;
import com.riskfix.entity.FindingSeverity;
import com.riskfix.entity.FindingStatus;
import com.riskfix.repository.FindingRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class FindingServiceTest {

    @Mock
    FindingRepository findingRepository;

    @InjectMocks
    FindingService findingService;

    @Test
    void getAllFindingsReturnsMappedDtos() {
        Document doc = Document.builder().id(1L).filename("test.pdf").build();
        Finding f = Finding.builder()
                .id(1L)
                .code("FIND-001")
                .title("Test finding")
                .description("A description")
                .severity(FindingSeverity.HIGH)
                .status(FindingStatus.REMEDIATED)
                .auditYear(2024)
                .controlCode("AC-01")
                .sourceDocument(doc)
                .demoData(true)
                .build();
        when(findingRepository.findAll()).thenReturn(List.of(f));

        List<FindingDto> result = findingService.getAllFindings();

        assertThat(result).hasSize(1);
        assertThat(result.get(0).code()).isEqualTo("FIND-001");
        assertThat(result.get(0).severity()).isEqualTo("HIGH");
        assertThat(result.get(0).status()).isEqualTo("REMEDIATED");
        assertThat(result.get(0).sourceDocumentId()).isEqualTo(1L);
        assertThat(result.get(0).demoData()).isTrue();
    }

    @Test
    void getAllFindingsWithNoSourceDocumentReturnsNullSourceDocumentId() {
        Finding f = Finding.builder()
                .id(2L)
                .code("FIND-002")
                .title("Test")
                .severity(FindingSeverity.MEDIUM)
                .status(FindingStatus.OPEN)
                .demoData(false)
                .build();
        when(findingRepository.findAll()).thenReturn(List.of(f));

        List<FindingDto> result = findingService.getAllFindings();

        assertThat(result.get(0).sourceDocumentId()).isNull();
    }
}
