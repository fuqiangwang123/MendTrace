"""Read-only comparison of two evidence-checked frozen run records."""
from .contracts import RunSpec, compare_runs
from .runner import summarize_run


def compare_outputs(baseline_output, enhanced_output):
    baseline = summarize_run(baseline_output)
    enhanced = summarize_run(enhanced_output)
    before_ids = baseline['run']['selected_case_ids']
    after_ids = enhanced['run']['selected_case_ids']
    if before_ids != after_ids:
        raise ValueError('comparison requires the same ordered frozen denominator')
    result = compare_runs(RunSpec(**baseline['run']['spec']), RunSpec(**enhanced['run']['spec']),
                          baseline['results'], enhanced['results'], before_ids)
    result['evidence_issues'] = {'baseline': baseline['evidence_issues'], 'enhanced': enhanced['evidence_issues']}
    return result
