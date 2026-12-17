package com.riskfix.entity;

import jakarta.persistence.*;
import lombok.*;

@Entity
@Table(name = "findings")
@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class Finding {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String code;

    @Column(nullable = false)
    private String title;

    @Column(length = 2000)
    private String description;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private FindingSeverity severity;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private FindingStatus status;

    private Integer auditYear;

    private String controlCode;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "source_document_id")
    private Document sourceDocument;

    @Builder.Default
    private boolean demoData = false;
}
