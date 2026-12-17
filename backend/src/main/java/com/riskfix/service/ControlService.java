package com.riskfix.service;

import com.riskfix.dto.ControlDto;
import com.riskfix.entity.Control;
import com.riskfix.repository.ControlRepository;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class ControlService {

    private final ControlRepository controlRepository;

    public ControlService(ControlRepository controlRepository) {
        this.controlRepository = controlRepository;
    }

    public List<ControlDto> getAllControls() {
        return controlRepository.findAll().stream()
                .map(this::toDto)
                .toList();
    }

    private ControlDto toDto(Control c) {
        return new ControlDto(
                c.getId(),
                c.getCode(),
                c.getName(),
                c.getStatus() != null ? c.getStatus().name() : null,
                c.getLastReviewedAt(),
                c.getEvidenceStatus() != null ? c.getEvidenceStatus().name() : null,
                c.isDemoData()
        );
    }
}
