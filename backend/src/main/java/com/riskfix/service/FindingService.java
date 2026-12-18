package com.riskfix.service;

import com.riskfix.dto.FindingDto;
import com.riskfix.entity.Finding;
import com.riskfix.repository.FindingRepository;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class FindingService {

    private final FindingRepository findingRepository;

    public FindingService(FindingRepository findingRepository) {
        this.findingRepository = findingRepository;
    }

    public List<FindingDto> getAllFindings() {
        return findingRepository.findAll().stream()
                .map(this::toDto)
                .toList();
    }

    private FindingDto toDto(Finding f) {
        return new FindingDto(
                f.getId(),
                f.getCode(),
                f.getTitle(),
                f.getDescription(),
                f.getSeverity() != null ? f.getSeverity().name() : null,
                f.getStatus() != null ? f.getStatus().name() : null,
                f.getAuditYear(),
                f.getControlCode(),
                f.getSourceDocument() != null ? f.getSourceDocument().getId() : null,
                f.isDemoData()
        );
    }
}
