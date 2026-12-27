# G1–G9 Evaluation Summary (offline, suite=`all`)

- **Generated at:** `2026-12-27T16:54:09.977752+00:00`
- **Fast model:** `deepseek-v4.1-flash-1214` (`https://api.nhubcode.io.vn/v1`)
- **Balanced model:** `claude-sonnet-5.5-high` (`https://api.nhubcode.io.vn/v1`)
- **Summary:** **12/12 steps passed** | Duration: `5.96s`

| Module | Step | Status | Exit | Duration |
| --- | --- | --- | --- | --- |
| Core-BE | pytest -v | **PASS** | `0` | `2.28s` |
| Core-FE | tsc --noEmit && npm run build | **PASS** | `0` | `2.24s` |
| G1 | g1_effort_sweep (offline) | **PASS** | `0` | `0.17s` |
| G2 | g2_skill | **PASS** | `0` | `0.21s` |
| G3 | g3_tool_mcp | **PASS** | `0` | `0.09s` |
| G4 | g4_agent_e2e (offline) | **PASS** | `0` | `0.17s` |
| G5 | g5_multi_vs_single | **PASS** | `0` | `0.15s` |
| G6 | g6_evaluator_loop | **PASS** | `0` | `0.14s` |
| G6 | g6_calibrate_evaluator | **PASS** | `0` | `0.14s` |
| G7 | g7_workflow | **PASS** | `0` | `0.15s` |
| G8 | g8_harness | **PASS** | `0` | `0.17s` |
| G9 | g9_rag (2-tier) | **PASS** | `0` | `0.05s` |

## Metrics

```json
{
  "G2_skill": {
    "release_gate_passed": true,
    "triggers": "20/20 (P=1.0, R=1.0)",
    "outcome_vs_baseline": "2/8 -> 8/8"
  },
  "G3_tool_mcp": {
    "passed": 16,
    "total": 16,
    "all_write_tools_have_idempotency_key": true,
    "secret_redaction_passed": true
  },
  "G3_tool_selection_live": {
    "passed": 8,
    "total": 10,
    "accuracy": 0.8
  },
  "G4_agent_offline": {
    "pass_rate": "20/20 (100.0%)",
    "latency_p50_ms": 0.32,
    "latency_p95_ms": 0.84,
    "rag_accuracy": 1.0
  },
  "G5_multi_agent": {
    "avg_token_savings_pct": 46.1,
    "routing_accuracy": 1.0,
    "write_tool_isolated_to_order_only": true
  },
  "G6_calibration": {
    "agreement": 0.9143,
    "f1": 0.9388,
    "cohen_kappa": 0.7961
  },
  "G7_workflow": {
    "w01_all_assertions_passed": true,
    "w02_quality_vs_cost": {
      "scenarios": 8,
      "baseline_concat_no_evaluator": {
        "avg_rubric_score": 5.125,
        "max_score": 6,
        "avg_output_tokens_est": 46.0,
        "est_output_cost_usd_per_task": 5.1e-05,
        "p95_merge_latency_ms": 0.261
      },
      "parallel_crosscheck_evaluator": {
        "avg_rubric_score": 6.0,
        "max_score": 6,
        "avg_output_tokens_est": 43.25,
        "est_output_cost_usd_per_task": 4.8e-05,
        "p95_merge_latency_ms": 0.633,
        "duplicates_removed": 4,
        "conflicts_caught": 1,
        "quality_delta_vs_baseline": 0.875,
        "extra_cost_usd_per_task": -3e-06
      }
    }
  },
  "G8_harness": {
    "all_assertions_passed": true
  },
  "G9_rag": {
    "passed": "10/10",
    "retrieval_metrics": {
      "recall_at_1": 1,
      "recall_at_3": 1,
      "precision_at_3": 0.9048,
      "mrr": 1.0,
      "abstention_rate": 0.3,
      "expected_abstention_rate": 0.3,
      "abstain_accuracy": 1.0,
      "chunk_metadata_complete": true
    },
    "generation_metrics": {
      "faithfulness_rate": 1,
      "citation_accuracy": 1,
      "exact_not_found_compliance": 1,
      "exact_not_found_wording": "Hiện bên mình chưa có thông tin về vấn đề này trong tài liệu cửa hàng. Bạn liên hệ trực tiếp cửa hàng để được hỗ trợ thêm nhé."
    }
  },
  "G4_multi_trial_live": {
    "model": "deepseek-v4.1-flash-1214",
    "k": 3,
    "tasks": 4,
    "mean_pass_at_k": 1.0,
    "mean_pass_hat_k": 1.0
  },
  "G4_G9_agent_live": {
    "passed": "19/20 (95.0%)",
    "avg_tokens": 12695.6,
    "latency_p50_ms": 40651.29,
    "latency_p95_ms": 75741.96,
    "rag_metrics": {
      "total": 5,
      "accuracy": 1.0,
      "abstention_rate": 0.2,
      "expected_abstention_rate": 0.2,
      "false_abstentions": 0,
      "missed_abstentions": 0
    },
    "by_category": {
      "catalog": {
        "passed": 5,
        "total": 5
      },
      "size": {
        "passed": 3,
        "total": 3
      },
      "rag": {
        "passed": 5,
        "total": 5
      },
      "order": {
        "passed": 4,
        "total": 4
      },
      "mixed_security": {
        "passed": 2,
        "total": 3
      }
    },
    "failed_ids": [
      "mix-01"
    ]
  }
}
```
