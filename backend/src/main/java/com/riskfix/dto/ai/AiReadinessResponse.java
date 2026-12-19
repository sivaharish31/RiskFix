package com.riskfix.dto.ai;

import com.riskfix.dto.MemoryItemDto;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiReadinessResponse {
    private Integer targetYear;
    private String summary;
    private List<AiReadinessControl> controls;
    private List<MemoryItemDto> basedOn;
    private String generatedAt;
}
