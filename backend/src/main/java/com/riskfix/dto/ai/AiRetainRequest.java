package com.riskfix.dto.ai;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiRetainRequest {
    private Long documentId;
    private String filename;
    private List<ExtractedFinding> findings;
    private List<ExtractedControl> controls;
    private List<ExtractedEvidence> evidence;
}
