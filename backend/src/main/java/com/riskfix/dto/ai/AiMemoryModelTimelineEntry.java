package com.riskfix.dto.ai;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiMemoryModelTimelineEntry {
    private String snapshotId;
    private String capturedAt;
    private String afterDocument;
    private String content;
    private String contentFormat;
}
