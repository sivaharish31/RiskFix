package com.riskfix.entity;

import jakarta.persistence.*;
import lombok.*;

@Entity
@Table(name = "evidence")
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class Evidence {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(length = 2000)
    private String description;

    private String findingCode;

    private String controlCode;

    private String observedAt;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private EvidenceStatus status;

    @Builder.Default
    private boolean demoData = false;
}
