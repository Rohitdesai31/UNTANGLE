/**
 * Browser storage utility for UNTANGLE workflow state persistence.
 *
 * Persists:
 * - Active job ID
 * - Current workflow step ('upload', 'processing', 'pid', 'results')
 * - Selected tag / symbol
 *
 * Note: Never stores raw file contents or sensitive data in browser storage.
 */

const STORAGE_KEYS = {
  JOB_ID: "untangle_active_job_id",
  STEP: "untangle_workflow_step",
  SELECTED_TAG: "untangle_selected_tag",
};

export const WORKFLOW_STEPS = ["upload", "processing", "pid", "results"];

export function getStoredJobId() {
  try {
    return localStorage.getItem(STORAGE_KEYS.JOB_ID) || null;
  } catch {
    return null;
  }
}

export function setStoredJobId(jobId) {
  try {
    if (jobId) {
      localStorage.setItem(STORAGE_KEYS.JOB_ID, jobId);
    } else {
      localStorage.removeItem(STORAGE_KEYS.JOB_ID);
    }
  } catch {
    // Ignore storage quota or access errors
  }
}

export function getStoredStep() {
  try {
    const step = localStorage.getItem(STORAGE_KEYS.STEP);
    return WORKFLOW_STEPS.includes(step) ? step : null;
  } catch {
    return null;
  }
}

export function setStoredStep(step) {
  try {
    if (step && WORKFLOW_STEPS.includes(step)) {
      localStorage.setItem(STORAGE_KEYS.STEP, step);
    } else {
      localStorage.removeItem(STORAGE_KEYS.STEP);
    }
  } catch {
    // Ignore
  }
}

export function getStoredSelectedTag() {
  try {
    return localStorage.getItem(STORAGE_KEYS.SELECTED_TAG) || null;
  } catch {
    return null;
  }
}

export function setStoredSelectedTag(tag) {
  try {
    if (tag) {
      localStorage.setItem(STORAGE_KEYS.SELECTED_TAG, tag);
    } else {
      localStorage.removeItem(STORAGE_KEYS.SELECTED_TAG);
    }
  } catch {
    // Ignore
  }
}

export function clearWorkflowState() {
  try {
    localStorage.removeItem(STORAGE_KEYS.JOB_ID);
    localStorage.removeItem(STORAGE_KEYS.STEP);
    localStorage.removeItem(STORAGE_KEYS.SELECTED_TAG);
  } catch {
    // Ignore
  }
}

export function getUrlParams() {
  if (typeof window === "undefined") {
    return { step: null, jobId: null, tag: null };
  }
  const params = new URLSearchParams(window.location.search);
  const step = params.get("step");
  const jobId = params.get("job") || params.get("job_id");
  const tag = params.get("tag");

  return {
    step: WORKFLOW_STEPS.includes(step) ? step : null,
    jobId: jobId || null,
    tag: tag || null,
  };
}

export function updateUrl(step, jobId, tag) {
  if (typeof window === "undefined" || !window.history?.pushState) {
    return;
  }

  const params = new URLSearchParams();
  if (step && step !== "upload") {
    params.set("step", step);
  }
  if (jobId) {
    params.set("job", jobId);
  }
  if (tag) {
    params.set("tag", tag);
  }

  const query = params.toString();
  const newUrl = query ? `${window.location.pathname}?${query}` : window.location.pathname;

  const currentState = window.history.state || {};
  if (currentState.step !== step || currentState.jobId !== jobId || currentState.tag !== tag) {
    window.history.pushState({ step, jobId, tag }, "", newUrl);
  }
}
