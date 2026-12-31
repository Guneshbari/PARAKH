"""Versioned English and Hindi explanation template catalogs across all 7 domains (Priority 8)."""
from __future__ import annotations

from typing import Dict

CATALOG_VERSIONS: Dict[str, str] = {
    "en": "credora-explanations-en-v1.0.0",
    "hi": "credora-explanations-hi-v1.0.0",
}

# Each template key maps to {"en": {...}, "hi": {...}} with identical placeholder names.
EXPLANATION_TEMPLATES: Dict[str, Dict[str, Dict[str, str]]] = {
    "STUDENT_ASSESSMENT.DEFAULT": {
        "en": {
            "title": "Student Financial Assessment ({classification})",
            "summary": "Deterministic student assessment ({classification}) under policy {policy_version} with credit score {score_display} and confidence {confidence_display}.",
            "detail_1": "This assessment evaluates verified and declared student funding, recurring expenses, and liquid reserves under policy {policy_version}.",
            "detail_2": "Summary note: {source_summary}",
            "limitation": "This deterministic assessment is separate from loan approval and repayment affordability.",
        },
        "hi": {
            "title": "छात्र वित्तीय मूल्यांकन ({classification})",
            "summary": "नीति {policy_version} के तहत छात्र मूल्यांकन ({classification}) — क्रेडिट स्कोर {score_display} और विश्वास स्तर {confidence_display}।",
            "detail_1": "यह मूल्यांकन नीति {policy_version} के अंतर्गत सत्यापित और घोषित छात्र सहायता, नियमित खर्च और तरलता भंडार का आकलन करता है।",
            "detail_2": "सारांश टिप्पणी: {source_summary}",
            "limitation": "यह मूल्यांकन ऋण स्वीकृति या पुनर्भुगतान वहनीयता से अलग है।",
        },
    },
    "GIG_WORKER_ASSESSMENT.DEFAULT": {
        "en": {
            "title": "Gig Worker Risk Assessment ({classification})",
            "summary": "Gig Worker risk tier is {classification} (score: {score_display}, risk probability: {prob_display}) under model {policy_version}.",
            "detail_1": "Risk classification reflects historical payout telemetry and volatility features; it is distinct from repayment affordability.",
            "detail_2": "Assessment note: {source_summary}",
            "limitation": "Credit risk probability does not measure monthly cashflow affordability or guarantee loan approval.",
        },
        "hi": {
            "title": "गिग वर्कर जोखिम मूल्यांकन ({classification})",
            "summary": "मॉडल {policy_version} के तहत गिग वर्कर ऋण जोखिम स्तर {classification} है (स्कोर: {score_display}, जोखिम संभावना: {prob_display})।",
            "detail_1": "ऋण जोखिम वर्गीकरण ऐतिहासिक भुगतान और आय अस्थिरता को दर्शाता है; यह पुनर्भुगतान वहनीयता से अलग है।",
            "detail_2": "मूल्यांकन टिप्पणी: {source_summary}",
            "limitation": "ऋण जोखिम संभावना मासिक वहनीयता को नहीं मापती और न ही ऋण स्वीकृति की गारंटी देती है।",
        },
    },
    "INCOME_AGGREGATION.DEFAULT": {
        "en": {
            "title": "Multi-Source Income Summary ({classification})",
            "summary": "Net settled income across {source_count} source(s) is {net_settled_fmt} (pending: {pending_fmt}, delayed: {delayed_fmt}).",
            "detail_1": "Recurrence classification is {classification}. Pending or delayed payouts are excluded from settled cashflow.",
            "detail_2": "Observation window: {window_start} to {window_end}.",
            "limitation": "Historical settled income does not guarantee future platform earnings.",
        },
        "hi": {
            "title": "बहु-स्रोत आय सारांश ({classification})",
            "summary": "{source_count} स्रोत(ओं) से कुल प्राप्त शुद्ध आय {net_settled_fmt} है (लंबित: {pending_fmt}, विलंबित: {delayed_fmt})।",
            "detail_1": "आय नियमितता वर्गीकरण {classification} है। लंबित या विलंबित भुगतान प्राप्त नकद आय में शामिल नहीं हैं।",
            "detail_2": "अवलोकन अवधि: {window_start} से {window_end}।",
            "limitation": "ऐतिहासिक प्राप्त आय भविष्य की कमाई की गारंटी नहीं देती।",
        },
    },
    "SCENARIO_SIMULATION.DEFAULT": {
        "en": {
            "title": "Income Scenario Simulation ({classification})",
            "summary": "Simulated monthly income — Expected: {expected_fmt}, Stress: {stress_fmt}, Optimistic: {optimistic_fmt} (Fixed baseline: {baseline_fmt}).",
            "detail_1": "Data sufficiency tier: {classification}. Horizon: {horizon} ({granularity}).",
            "detail_2": "Stress scenario models adverse working-day reductions, income gaps, and payout delays.",
            "limitation": "Scenario projections are planning simulations under versioned assumptions, not guaranteed future earnings.",
        },
        "hi": {
            "title": "आय परिदृश्य सिमुलेशन ({classification})",
            "summary": "अनुमानित मासिक आय — अपेक्षित परिदृश्य: {expected_fmt}, तनाव परिदृश्य: {stress_fmt}, आशावादी: {optimistic_fmt} (निश्चित आधार: {baseline_fmt})।",
            "detail_1": "डेटा पर्याप्तता स्तर: {classification}। अवधि: {horizon} ({granularity})।",
            "detail_2": "तनाव परिदृश्य कार्यदिवसों में कमी, आय अंतराल और भुगतान विलंब के प्रभाव को दर्शाता है।",
            "limitation": "परिदृश्य अनुमान केवल योजना सिमुलेशन हैं, भविष्य की निश्चित आय नहीं।",
        },
    },
    "AFFORDABILITY.DEFAULT": {
        "en": {
            "title": "Repayment Affordability Assessment ({classification})",
            "summary": "Classification: {classification} for proposed EMI {proposed_emi_fmt}. Max sustainable EMI — Expected: {max_expected_fmt}, Stress: {max_stress_fmt}.",
            "detail_1": "Eligible liquid reserves: {liquid_reserves_fmt} vs required minimum reserve: {required_reserve_fmt}.",
            "detail_2": "Assessment note: {source_summary}",
            "limitation": "Affordability classification evaluates repayment capacity under configured safeguards and is not a loan approval.",
        },
        "hi": {
            "title": "पुनर्भुगतान वहनीयता मूल्यांकन ({classification})",
            "summary": "प्रस्तावित ईएमआई {proposed_emi_fmt} के लिए वर्गीकरण: {classification}। अधिकतम वहनीय ईएमआई — अपेक्षित: {max_expected_fmt}, तनाव परिदृश्य: {max_stress_fmt}।",
            "detail_1": "उपलब्ध तरलता भंडार: {liquid_reserves_fmt} (आवश्यक न्यूनतम भंडार: {required_reserve_fmt})।",
            "detail_2": "मूल्यांकन टिप्पणी: {source_summary}",
            "limitation": "वहनीयता वर्गीकरण केवल भुगतान क्षमता का आकलन है और यह ऋण स्वीकृति नहीं है।",
        },
    },
    "REPAYMENT_OPTIMIZATION.DEFAULT": {
        "en": {
            "title": "Adaptive Repayment Optimization ({classification})",
            "summary": "Outcome: {classification}. Evaluated {total_candidates} simulated plans: {feasible_count} feasible, {infeasible_count} infeasible, {insufficient_count} insufficient-evidence.",
            "detail_1": "Top feasible plan installment: {top_installment_fmt}, total interest: {top_interest_fmt}, stress headroom: {top_headroom_fmt}.",
            "detail_2": "Summary: {source_summary}",
            "limitation": "Simulated repayment schedules use caller-configured rates and fees and do NOT constitute loan offers.",
        },
        "hi": {
            "title": "अनुकूली पुनर्भुगतान अनुकूलन ({classification})",
            "summary": "परिणाम: {classification}। {total_candidates} सिम्युलेटेड योजनाओं का मूल्यांकन: {feasible_count} व्यावहारिक (feasible), {infeasible_count} अव्यावहारिक, {insufficient_count} अपर्याप्त प्रमाण।",
            "detail_1": "शीर्ष व्यावहारिक योजना किस्त: {top_installment_fmt}, कुल ब्याज: {top_interest_fmt}, तनाव क्षमता अंतर: {top_headroom_fmt}।",
            "detail_2": "सारांश: {source_summary}",
            "limitation": "ये सिम्युलेटेड पुनर्भुगतान योजनाएं केवल अनुमान हैं और किसी ऋण प्रस्ताव का प्रतिनिधित्व नहीं करतीं।",
        },
    },
    "FINANCIAL_MONITORING.DEFAULT": {
        "en": {
            "title": "Financial Stress Monitoring Signal ({classification})",
            "summary": "Signal {signal_code} ({classification}, status: {warning_status}): observed {observed_fmt} vs baseline {baseline_fmt}.",
            "detail_1": "Observation window: {window_start} to {window_end}. Evidence fresh: {evidence_fresh}.",
            "detail_2": "Signal detail: {source_summary}",
            "limitation": "Early-warning signals are informational monitoring notices, not credit rejections or predictions.",
        },
        "hi": {
            "title": "वित्तीय तनाव निगरानी संकेत ({classification})",
            "summary": "संकेत {signal_code} ({classification}, स्थिति: {warning_status}): वर्तमान {observed_fmt} बनाम आधार {baseline_fmt}।",
            "detail_1": "अवलोकन अवधि: {window_start} से {window_end}। प्रमाण अद्यतन: {evidence_fresh}।",
            "detail_2": "संकेत विवरण: {source_summary}",
            "limitation": "प्रारंभिक चेतावनी संकेत केवल सूचनात्मक हैं, ऋण अस्वीकृति या भविष्यवाणी नहीं।",
        },
    },
}
