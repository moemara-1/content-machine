const state = {
  currentRoute: "/",
  geminiIntegration: null,
  openaiIntegration: null,
  developerMode: false,
  projects: [],
  selectedProjectId: null,
  selectedProject: null,
  recipe: null,
  ideas: [],
  episodes: [],
  assets: [],
  sources: [],
  clipJobs: [],
  renderJobs: [],
  publishJobs: [],
  tiktokUploaderStatus: null,
  globalOutputs: [],
  globalPublishJobs: [],
  activeWorkspaceSection: "overview",
  selectedIdeaId: null,
  selectedEpisodeId: null,
  selectedClipJobId: null,
  latestRenderJob: null,
  clipJobRenderInFlightId: null,
};

const els = {};
const RENDER_AUTO_POLL_MS = 4500;
const CLIP_JOB_AUTO_POLL_MS = 2200;
let renderAutoRefreshTimer = null;
let renderRefreshInFlight = false;
let clipJobAutoRefreshTimer = null;
let clipJobRefreshInFlight = false;

document.addEventListener("DOMContentLoaded", () => {
  state.developerMode = window.localStorage.getItem("developerMode") === "1";
  bindElements();
  bindEvents();
  syncRouteFromLocation();
  loadIntegrationStatus();
  loadProjects();
  if (isGlobalOutputsRoute()) {
    loadGlobalOutputs();
  }
  if (isGlobalPublishRoute()) {
    loadGlobalPublishQueue();
  }
  window.addEventListener("popstate", () => {
    syncRouteFromLocation();
    loadProjects();
    if (isGlobalOutputsRoute()) {
      loadGlobalOutputs();
    }
    if (isGlobalPublishRoute()) {
      loadGlobalPublishQueue();
    }
  });
  window.addEventListener("beforeunload", () => {
    stopRenderAutoRefresh();
    stopClipJobAutoRefresh();
  });
});

function bindElements() {
  const ids = [
    "sidebarProjectBlock",
    "projectList",
    "projectListTitle",
    "refreshProjectsButton",
    "openHomeView",
    "openGenerativeStudio",
    "openRemixStudio",
    "openOutputsView",
    "openPublishView",
    "openSettingsView",
    "chooserGenerativeCard",
    "chooserRemixStudioCard",
    "chooserSeriesCard",
    "chooserMemeCard",
    "chooserRemixCard",
    "chooserEditorialRemixCard",
    "chooserOutputsLink",
    "chooserPublishLink",
    "chooserSettingsLink",
    "geminiClientSecretInput",
    "geminiConnectionButton",
    "reloadCurrentButton",
    "startNewProjectButton",
    "deleteProjectButton",
    "workspaceTabs",
    "openOverviewSection",
    "openInputsSection",
    "openBuildSection",
    "openPublishSection",
    "studioIntroPanel",
    "projectCreationPanel",
    "briefForm",
    "projectFeatureInput",
    "recipeFamilySelect",
    "recipeFieldWrapper",
    "recipeFieldLabel",
    "briefNameLabel",
    "clipRemixSetupFields",
    "masterBriefLabel",
    "referenceUrlsLabel",
    "workspaceEyebrow",
    "workspaceTitle",
    "studioEyebrow",
    "studioTitle",
    "studioNote",
    "briefEyebrow",
    "briefTitle",
    "briefNote",
    "createBriefSubmitButton",
    "directCutPanel",
    "directCutForm",
    "outputsLibraryPanel",
    "globalOutputCount",
    "globalOutputs",
    "globalPublishPanel",
    "globalPublishCount",
    "globalPublishQueue",
    "settingsPanel",
    "settingsGeminiStatus",
    "settingsGeminiButton",
    "settingsOpenAiStatus",
    "settingsOpenAiButton",
    "developerModeToggle",
    "dashboardGrid",
    "overviewEyebrow",
    "overviewTitle",
    "selectedProjectFeatureBadge",
    "selectedProjectRecipeBadge",
    "projectSummary",
    "projectOutputsEyebrow",
    "projectOutputsTitle",
    "refineBriefForm",
    "refineBriefLabel",
    "refineBriefSubmitButton",
    "uploadAssetForm",
    "assetList",
    "assetCount",
    "createSourceForm",
    "sourceList",
    "sourceCount",
    "sourceLibrarySection",
    "generateIdeasForm",
    "ideaList",
    "ideaCount",
    "createEpisodeForm",
    "episodeList",
    "episodeCount",
    "analyzeClipJobForm",
    "clipJobList",
    "clipJobCount",
    "clipJobDetails",
    "renderEpisodeForm",
    "renderSummary",
    "promptPacket",
    "approvePlanButton",
    "retryBlockedRenderButton",
    "refreshRenderButton",
    "approvePreviewButton",
    "publishEpisodeForm",
    "publishQueue",
    "tiktokUploaderStatus",
    "startTikTokLoginButton",
    "refreshTikTokUploaderButton",
    "projectOutputCount",
    "projectOutputs",
    "generativePanel",
    "remixPanel",
    "renderPanel",
    "publishPanel",
    "inputsEyebrow",
    "inputsTitle",
    "inputsNote",
    "generativeEyebrow",
    "generativeTitle",
    "generativeNote",
    "ideaSectionLabel",
    "episodeSectionLabel",
    "createEpisodeLabel",
    "createEpisodeButton",
    "remixEyebrow",
    "remixTitle",
    "remixNote",
    "renderEyebrow",
    "renderTitle",
    "renderNote",
    "toast",
  ];
  for (const id of ids) {
    els[id] = document.getElementById(id);
    if (!els[id]) {
      console.warn(`[ui] Missing expected element #${id}`);
    }
  }
}

function bindEvents() {
  els.openHomeView.addEventListener("click", () => navigateTo("/"));
  els.openGenerativeStudio.addEventListener("click", () => navigateTo("/generative"));
  els.openRemixStudio.addEventListener("click", () => navigateTo("/remix"));
  els.openOutputsView.addEventListener("click", () => navigateTo("/outputs"));
  els.openPublishView.addEventListener("click", () => navigateTo("/publish"));
  els.openSettingsView.addEventListener("click", () => navigateTo("/settings"));
  els.chooserGenerativeCard.addEventListener("click", () => navigateTo("/generative"));
  els.chooserRemixStudioCard.addEventListener("click", () => navigateTo("/remix"));
  els.chooserSeriesCard.addEventListener("click", () => navigateTo("/generative/series-3d"));
  els.chooserMemeCard.addEventListener("click", () => navigateTo("/generative/meme"));
  els.chooserRemixCard.addEventListener("click", () => navigateTo("/remix"));
  els.chooserEditorialRemixCard.addEventListener("click", () => navigateTo("/remix"));
  els.chooserOutputsLink.addEventListener("click", () => navigateTo("/outputs"));
  els.chooserPublishLink.addEventListener("click", () => navigateTo("/publish"));
  els.chooserSettingsLink.addEventListener("click", () => navigateTo("/settings"));
  els.refreshProjectsButton.addEventListener("click", () => loadProjects());
  els.geminiConnectionButton.addEventListener("click", () => onGeminiConnection());
  els.settingsGeminiButton.addEventListener("click", () => onGeminiConnection());
  els.geminiClientSecretInput.addEventListener("change", onGeminiClientSecretSelected);
  els.settingsOpenAiButton.addEventListener("click", () => onOpenAIConnection());
  els.developerModeToggle.addEventListener("change", onToggleDeveloperMode);
  els.reloadCurrentButton.addEventListener("click", () => reloadSelectedProject());
  els.startNewProjectButton.addEventListener("click", () => openProjectCreation());
  els.deleteProjectButton.addEventListener("click", () => onDeleteProject());
  els.openOverviewSection.addEventListener("click", () => setWorkspaceSection("overview"));
  els.openInputsSection.addEventListener("click", () => setWorkspaceSection("inputs"));
  els.openBuildSection.addEventListener("click", () => setWorkspaceSection("build"));
  els.openPublishSection.addEventListener("click", () => setWorkspaceSection("publish"));
  els.briefForm.addEventListener("submit", onCreateProjectFromBrief);
  els.directCutForm.addEventListener("submit", onCreateDirectCutSession);
  els.refineBriefForm.addEventListener("submit", onRefineBrief);
  els.uploadAssetForm.addEventListener("submit", onUploadAsset);
  els.createSourceForm.addEventListener("submit", onCreateSource);
  els.generateIdeasForm.addEventListener("submit", onGenerateIdeas);
  els.createEpisodeForm.addEventListener("submit", onCreateEpisode);
  els.analyzeClipJobForm.addEventListener("submit", onAnalyzeClipSource);
  els.renderEpisodeForm.addEventListener("submit", onPrepareRenderPlan);
  els.approvePlanButton.addEventListener("click", onApproveRenderPlan);
  els.retryBlockedRenderButton.addEventListener("click", onRetryBlockedRender);
  els.refreshRenderButton.addEventListener("click", onRefreshRender);
  els.approvePreviewButton.addEventListener("click", onApprovePreview);
  els.publishEpisodeForm.addEventListener("submit", onPublishEpisode);
  els.publishQueue.addEventListener("click", onPublishQueueClick);
  els.startTikTokLoginButton.addEventListener("click", onStartTikTokUploaderLogin);
  els.refreshTikTokUploaderButton.addEventListener("click", () => loadTikTokUploaderStatus(true));
  syncStudioMode();
  renderGeminiConnectionButton();
  renderOpenAIConnectionButton();
}

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  const isFormData = options.body instanceof FormData;
  if (!isFormData && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(path, { ...options, headers });
  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json") ? await response.json() : await response.text();
  if (!response.ok) {
    const detail = typeof payload === "string" ? payload : payload.detail || JSON.stringify(payload);
    throw new Error(detail);
  }
  return payload;
}

async function safeApi(path) {
  try {
    return await api(path);
  } catch {
    return null;
  }
}

async function loadIntegrationStatus() {
  try {
    state.geminiIntegration = await api("/api/settings/integrations/gemini");
  } catch (error) {
    console.warn("[ui] Failed to load Gemini integration status", error);
  }
  try {
    state.openaiIntegration = await api("/api/settings/integrations/openai");
  } catch (error) {
    console.warn("[ui] Failed to load OpenAI integration status", error);
  }
  renderGeminiConnectionButton();
  renderOpenAIConnectionButton();
}

function currentRouteConfig() {
  const route = state.currentRoute || "/";
  const configs = {
    "/": { kind: "home", title: "Content Engine" },
    "/generative": { kind: "generative_home", title: "Generative Studio", feature: "generative_studio" },
    "/generative/series-3d": { kind: "series", title: "3D Series", feature: "generative_studio", recipe: "series_3d" },
    "/generative/meme": { kind: "meme", title: "Meme Studio", feature: "generative_studio", recipe: "meme_video" },
    "/remix": { kind: "remix", title: "Clip Studio", feature: "clip_remix_studio", recipe: "clip_remix" },
    "/remix/cut": { kind: "remix", title: "Clip Studio", feature: "clip_remix_studio", recipe: "clip_remix" },
    "/remix/editorial": { kind: "remix", title: "Clip Studio", feature: "clip_remix_studio", recipe: "clip_remix" },
    "/outputs": { kind: "outputs", title: "Outputs Library" },
    "/publish": { kind: "publish", title: "Publish Queue" },
    "/settings": { kind: "settings", title: "Settings" },
  };
  return configs[route] || configs["/"];
}

function syncRouteFromLocation() {
  state.currentRoute = window.location.pathname || "/";
  syncStudioMode();
}

function currentRouteUsesProjects() {
  return ["series", "meme", "remix"].includes(currentRouteConfig().kind);
}

function isHomeRoute() {
  return currentRouteConfig().kind === "home";
}

function isGlobalOutputsRoute() {
  return currentRouteConfig().kind === "outputs";
}

function isGlobalPublishRoute() {
  return currentRouteConfig().kind === "publish";
}

function isSettingsRoute() {
  return currentRouteConfig().kind === "settings";
}

function clearSelectedProjectState() {
  stopRenderAutoRefresh();
  stopClipJobAutoRefresh();
  state.selectedProjectId = null;
  state.selectedProject = null;
  state.recipe = null;
  state.ideas = [];
  state.episodes = [];
  state.assets = [];
  state.sources = [];
  state.clipJobs = [];
  state.renderJobs = [];
  state.publishJobs = [];
  state.tiktokUploaderStatus = null;
  state.selectedIdeaId = null;
  state.selectedEpisodeId = null;
  state.selectedClipJobId = null;
  state.latestRenderJob = null;
  state.clipJobRenderInFlightId = null;
}

function navigateTo(path) {
  if (window.location.pathname !== path) {
    window.history.pushState({}, "", path);
  }
  syncRouteFromLocation();
  if (!currentRouteUsesProjects()) {
    clearSelectedProjectState();
  }
  renderProjectList();
  if (currentRouteUsesProjects() && state.selectedProjectId) {
    reloadSelectedProject();
  } else {
    resetWorkspace();
  }
  if (isGlobalOutputsRoute()) {
    loadGlobalOutputs();
  }
  if (isGlobalPublishRoute()) {
    loadGlobalPublishQueue();
  }
}

async function loadProjects() {
  try {
    const payload = await api(`/api/projects?include_dev=${state.developerMode ? "true" : "false"}`);
    state.projects = payload.projects || [];
    if (state.selectedProjectId) {
      const selected = state.projects.find((project) => project.project_id === state.selectedProjectId);
      if (!selected || !matchesRouteProject(selected)) {
        clearSelectedProjectState();
      }
    }
    renderProjectList();
    if (state.selectedProjectId && currentRouteUsesProjects()) {
      await reloadSelectedProject();
    } else {
      resetWorkspace();
    }
  } catch (error) {
    showToast(error.message, true);
  }
}

async function reloadSelectedProject() {
  if (!state.selectedProjectId) {
    resetWorkspace();
    return;
  }

  try {
    stopRenderAutoRefresh();
    stopClipJobAutoRefresh();
    const projectId = state.selectedProjectId;
    const [
      project,
      recipePayload,
      ideasPayload,
      episodesPayload,
      assetsPayload,
      sourcesPayload,
      clipJobsPayload,
      renderJobsPayload,
      publishJobsPayload,
    ] = await Promise.all([
      api(`/api/projects/${projectId}`),
      api(`/api/projects/${projectId}/recipe`),
      api(`/api/projects/${projectId}/ideas`),
      api(`/api/projects/${projectId}/episodes`),
      api(`/api/projects/${projectId}/assets`),
      api(`/api/projects/${projectId}/sources`),
      api(`/api/projects/${projectId}/clip-jobs`),
      api(`/api/projects/${projectId}/render-jobs`),
      api(`/api/projects/${projectId}/publish-jobs`),
    ]);

    state.selectedProject = project;
    state.recipe = recipePayload.recipe;
    state.ideas = ideasPayload.ideas || [];
    state.episodes = episodesPayload.episodes || [];
    state.assets = assetsPayload.uploaded_assets || [];
    state.sources = sourcesPayload.sources || [];
    state.clipJobs = clipJobsPayload.clip_jobs || [];
    state.renderJobs = renderJobsPayload.render_jobs || [];
    state.publishJobs = publishJobsPayload.publish_jobs || [];
    state.tiktokUploaderStatus = await safeApi("/api/settings/integrations/tiktok-uploader");
    state.activeWorkspaceSection = defaultWorkspaceSectionForCurrentProject();

    if (!state.selectedIdeaId || !state.ideas.some((idea) => idea.idea_id === state.selectedIdeaId)) {
      state.selectedIdeaId = state.ideas[0]?.idea_id || null;
    }
    if (!state.selectedEpisodeId || !state.episodes.some((episode) => episode.episode_id === state.selectedEpisodeId)) {
      state.selectedEpisodeId = state.episodes[0]?.episode_id || null;
    }
    if (!state.selectedClipJobId || !state.clipJobs.some((job) => job.clip_job_id === state.selectedClipJobId)) {
      state.selectedClipJobId = state.clipJobs[0]?.clip_job_id || null;
    }

    state.latestRenderJob = null;
    if (state.selectedEpisodeId) {
      state.latestRenderJob = await safeApi(`/api/episodes/${state.selectedEpisodeId}/render-jobs/latest`);
    }

    renderProjectList();
    renderWorkspace();
  } catch (error) {
    showToast(error.message, true);
  }
}

function renderProjectList() {
  els.projectList.innerHTML = "";
  const route = currentRouteConfig();
  const showProjectList = currentRouteUsesProjects();
  els.sidebarProjectBlock.classList.toggle("hidden", !showProjectList);
  if (!showProjectList) {
    return;
  }
  const laneProjects = state.projects.filter((project) => matchesRouteProject(project) && isUserFacingProject(project));
  const titles = {
    series: "Shows",
    meme: "Meme labs",
    remix: "Clip remix sessions",
  };
  const emptyMessages = {
    series: "No shows yet. Create one from the brief.",
    meme: "No meme labs yet. Create one from the brief.",
    remix: "No clip remix sessions yet. Drop a long video or YouTube link to create one.",
  };
  els.projectListTitle.textContent = titles[route.kind] || "Workspace items";

  if (!laneProjects.length) {
    els.projectList.innerHTML = `<div class="empty-state">${emptyMessages[route.kind] || "Nothing here yet."}</div>`;
    return;
  }

  for (const project of laneProjects) {
    const recipe = recipeForProject(project);
    const button = document.createElement("button");
    button.type = "button";
    button.className = `project-item ${project.project_id === state.selectedProjectId ? "is-active" : ""}`;
    button.innerHTML = `
      <strong>${escapeHtml(project.name)}</strong>
      <small>${escapeHtml(humanizeRecipeFamily(recipe))}</small>
      <div class="tag-row">
        <span class="pill ${project.status === "active" ? "success" : "muted"}">${escapeHtml(project.status)}</span>
      </div>
    `;
    button.addEventListener("click", async () => {
      state.selectedProjectId = project.project_id;
      await reloadSelectedProject();
    });
    els.projectList.appendChild(button);
  }
}

function renderWorkspace() {
  if (!state.selectedProject) {
    resetWorkspace();
    return;
  }

  const project = state.selectedProject;
  const route = currentRouteConfig();
  const feature = projectFeatureFor(project);
  const recipe = recipeForProject(project);
  els.workspaceTitle.textContent = project.name;
  els.workspaceEyebrow.textContent = workspaceEyebrowForRoute(route.kind, feature);
  els.selectedProjectFeatureBadge.textContent = humanizeProjectFeature(feature);
  els.selectedProjectFeatureBadge.className = "pill accent";
  els.selectedProjectRecipeBadge.textContent = humanizeRecipeFamily(recipe);
  els.selectedProjectRecipeBadge.className = "pill muted";

  syncProjectCreationVisibility();
  toggleWorkspaceSections();
  syncWorkspaceSectionVisibility();
  applyFeatureVisibility();
  syncStudioMode();
  renderProjectSummary();
  renderProjectOutputs();
  renderAssets();
  renderSources();
  renderIdeas();
  renderEpisodes();
  renderClipJobs();
  renderRenderJob();
  renderTikTokUploaderStatus();
  renderPublishQueue();
  syncFormDefaults();
  renderOpenAIConnectionButton();
}

function resetWorkspace() {
  stopRenderAutoRefresh();
  const route = currentRouteConfig();
  els.workspaceEyebrow.textContent = workspaceEyebrowForRoute(route.kind, route.feature);
  els.workspaceTitle.textContent = route.title;
  els.selectedProjectFeatureBadge.textContent = "No feature selected";
  els.selectedProjectFeatureBadge.className = "pill muted";
  els.selectedProjectRecipeBadge.textContent = "No recipe selected";
  els.selectedProjectRecipeBadge.className = "pill muted";
  toggleWorkspaceSections();
  syncWorkspaceSectionVisibility();
  syncProjectCreationVisibility();
  applyFeatureVisibility();
  syncStudioMode();
  els.projectSummary.textContent =
    "Select an item in this workspace to inspect its brief, references, outputs, and build state.";
  els.projectOutputCount.textContent = "0";
  els.projectOutputs.innerHTML = "No videos yet. Generate or remix a clip and it will appear here.";
  els.assetList.innerHTML = "No uploaded assets yet.";
  els.sourceList.innerHTML = "No sources attached yet.";
  els.ideaList.innerHTML = "No ideas yet.";
  els.episodeList.innerHTML = "No episodes yet.";
  els.clipJobList.innerHTML = "No clip analysis jobs yet.";
  els.clipJobDetails.textContent = "Select a clip job to approve candidates and render exports.";
  els.renderSummary.textContent = "No render job loaded yet. Choose an episode and start a render review when you are ready.";
  els.promptPacket.innerHTML = "";
  els.publishQueue.textContent = "No publish jobs yet. Render a clip, then queue it here for manual-first review.";
  els.tiktokUploaderStatus.textContent = "Select a project to inspect TikTok uploader status.";
  syncRenderControls(null);
  renderOpenAIConnectionButton();
}

function applyFeatureVisibility() {
  const feature = currentFeatureContext();
  const recipe = currentRecipeContext();
  const route = currentRouteConfig();
  const generative = feature === "generative_studio";
  const meme = recipe === "meme_video";
  const clipRemix = route.kind === "remix";

  els.createSourceForm.classList.toggle("hidden", generative);
  els.sourceLibrarySection.classList.toggle("hidden", generative);

  els.inputsEyebrow.textContent = generative ? "REFERENCE INPUTS" : "SOURCE INPUTS";
  els.inputsTitle.textContent = generative ? "Reference assets for generation" : "Source material for remixing";
  els.inputsNote.textContent = generative
    ? "Use uploads here for character boards, style references, meme templates, and any files that should steer generation."
    : "Bring in uploaded footage or a YouTube source, then approve the cuts you want to turn into short-form outputs.";

  els.generativeEyebrow.textContent = meme ? "MEME CONCEPTS AND DRAFTS" : "IDEAS AND EPISODES";
  els.generativeTitle.textContent = meme ? "Concept batches and drafts" : "Episode ideas and drafts";
  els.generativeNote.textContent = meme
    ? "Use this workspace to generate concept batches, choose the best format, and create meme drafts."
    : "Use this workspace to generate episode ideas, choose the best one, and create show episodes.";
  els.ideaSectionLabel.textContent = meme ? "Concept batches" : "Ideas";
  els.episodeSectionLabel.textContent = meme ? "Drafts" : "Episodes";
  els.createEpisodeLabel.textContent = meme ? "Selected concept" : "Selected idea";
  els.createEpisodeButton.textContent = meme ? "Create draft" : "Create episode";
  els.renderEyebrow.textContent = meme ? "PROMPT PACKET AND MEME RENDER" : "PROMPT PACKET AND RENDER";
  els.renderTitle.textContent = meme ? "Review prompts before export" : "Review prompts before spend";
  els.renderNote.textContent = meme
    ? "Meme drafts still use prompt review before the app spends on renders, but the prompts stay tighter and format-led."
    : "The prompt packet is the decision point before real generation spend starts.";
  els.remixEyebrow.textContent = clipRemix ? "CLIP REMIX" : "CLIP REMIX";
  els.remixTitle.textContent = "Analyze long-form source, pick the strongest cuts, export shorts";
  els.remixNote.textContent =
    "Bring in a long video or YouTube link, let the engine find viral-ready moments, then approve and export the strongest cuts.";
  if (els.refineBriefLabel) {
    els.refineBriefLabel.textContent = clipRemix
      ? "Refine remix guidance"
      : meme
        ? "Refine meme brief"
        : "Refine show brief";
  }
  if (els.refineBriefSubmitButton) {
    els.refineBriefSubmitButton.textContent = clipRemix
      ? "Update remix guidance"
      : meme
        ? "Update meme brief"
        : "Update show brief";
  }
}

function toggleWorkspaceSections() {
  const hasProject = Boolean(state.selectedProject);
  els.dashboardGrid.classList.toggle("hidden", !hasProject);
  els.workspaceTabs.classList.toggle("hidden", !hasProject);
}

function syncProjectCreationVisibility() {
  const hasProject = Boolean(state.selectedProject);
  const route = currentRouteConfig();
  const showChooser = ["home", "generative_home"].includes(route.kind);
  const showCreation = !hasProject && ["series", "meme"].includes(route.kind);
  const showDirectCut = !hasProject && route.kind === "remix";
  if (els.studioIntroPanel) {
    els.studioIntroPanel.classList.toggle("hidden", !showChooser);
  }
  if (els.projectCreationPanel) {
    els.projectCreationPanel.classList.toggle("hidden", !showCreation);
  }
  if (els.directCutPanel) {
    els.directCutPanel.classList.toggle("hidden", !showDirectCut);
  }
  els.outputsLibraryPanel.classList.toggle("hidden", !isGlobalOutputsRoute());
  els.globalPublishPanel.classList.toggle("hidden", !isGlobalPublishRoute());
  els.settingsPanel.classList.toggle("hidden", !isSettingsRoute());
  if (els.deleteProjectButton) {
    els.deleteProjectButton.classList.toggle("hidden", !hasProject || !currentRouteUsesProjects());
  }
  if (els.startNewProjectButton) {
    els.startNewProjectButton.textContent = newItemLabelForRoute(route.kind);
  }
}

function syncWorkspaceSectionVisibility() {
  const hasProject = Boolean(state.selectedProject);
  const section = state.activeWorkspaceSection || "overview";
  const feature = currentFeatureContext();
  els.dashboardGrid.classList.toggle("is-overview", hasProject && section === "overview");
  els.dashboardGrid.classList.toggle("is-inputs", hasProject && section === "inputs");
  els.dashboardGrid.classList.toggle("is-build", hasProject && section === "build");
  els.dashboardGrid.classList.toggle("is-publish", hasProject && section === "publish");
  for (const panel of document.querySelectorAll("[data-workspace-section]")) {
    const matchesSection = panel.dataset.workspaceSection === section;
    const featureScope = panel.dataset.featureScope;
    const matchesFeature = !featureScope || featureScope === feature;
    panel.classList.toggle("hidden", !hasProject || !matchesSection || !matchesFeature);
  }
  els.openOverviewSection.classList.toggle("is-active", section === "overview");
  els.openInputsSection.classList.toggle("is-active", section === "inputs");
  els.openBuildSection.classList.toggle("is-active", section === "build");
  els.openPublishSection.classList.toggle("is-active", section === "publish");
}

function setWorkspaceSection(section) {
  state.activeWorkspaceSection = section;
  syncWorkspaceSectionVisibility();
}

function renderProjectSummary() {
  const project = state.selectedProject;
  const recipe = state.recipe || {};
  const attachmentCount = (recipe.attachment_asset_ids || []).length;
  const referenceUrls = (recipe.reference_urls || []).join("\n");
  const feature = projectFeatureFor(project);
  const remixDefaults = recipe.model_defaults?.clip_remix_defaults || null;
  const route = currentRouteConfig();
  const summaryLabels = {
    series: { eyebrow: "SELECTED SHOW", title: "Show brief and setup" },
    meme: { eyebrow: "SELECTED MEME LAB", title: "Meme lab brief and setup" },
    remix: { eyebrow: "CLIP REMIX SESSION", title: "Session brief and source strategy" },
  };
  const labels = summaryLabels[route.kind] || { eyebrow: "SELECTED ITEM", title: "Workspace summary" };
  els.overviewEyebrow.textContent = labels.eyebrow;
  els.overviewTitle.textContent = labels.title;
  els.projectOutputsEyebrow.textContent = route.kind === "series" ? "SHOW OUTPUTS" : route.kind === "meme" ? "MEME OUTPUTS" : "REMIX OUTPUTS";
  els.projectOutputsTitle.textContent =
    route.kind === "series"
      ? "Finished clips inside this show"
      : route.kind === "meme"
        ? "Draft exports inside this meme lab"
        : "Finished shorts inside this remix session";
  els.projectSummary.innerHTML = `
    <div class="meta-grid">
      <div class="meta-item"><span>${route.kind === "series" ? "Studio" : "Feature"}</span><strong>${escapeHtml(humanizeProjectFeature(feature))}</strong></div>
      <div class="meta-item"><span>${route.kind === "series" ? "Pipeline" : "Recipe"}</span><strong>${escapeHtml(humanizeRecipeFamily(recipeForProject(project)))}</strong></div>
      <div class="meta-item"><span>${route.kind === "remix" ? "Target platforms" : "Platforms"}</span><strong>${escapeHtml((project.platform_targets || []).join(", "))}</strong></div>
      <div class="meta-item"><span>Attachments</span><strong>${attachmentCount}</strong></div>
    </div>
    <div class="data-card">
      <strong>${route.kind === "remix" ? "Remix brief" : route.kind === "meme" ? "Meme brief" : "Show brief"}</strong>
      <p>${escapeHtml(recipe.master_brief || "No brief saved yet.")}</p>
    </div>
    <div class="data-card">
      <strong>${route.kind === "meme" ? "Tone and format rules" : "Brand and tone rules"}</strong>
      <p>${escapeHtml((project.brand_rules || []).join(" · "))}</p>
    </div>
    <div class="data-card">
      <strong>${feature === "clip_remix_studio" ? "Source and reference URLs" : "Reference URLs"}</strong>
      <p>${referenceUrls ? escapeHtml(referenceUrls) : "No reference URLs saved yet."}</p>
    </div>
    ${
      remixDefaults
        ? `<div class="data-card">
            <strong>Clip remix defaults</strong>
            <p>${escapeHtml(
              `Analysis: ${humanizeClipAnalysisMode(remixDefaults.analysis_mode || "viral_intelligence")} · Framing: ${remixDefaults.framing_mode || "auto"} · Captions: ${remixDefaults.subtitle_preset || "clean"}`
            )}</p>
          </div>`
        : ""
    }
  `;

  els.refineBriefForm.master_brief.value = recipe.master_brief || "";
  els.refineBriefForm.reference_urls.value = (recipe.reference_urls || []).join("\n");
}

function collectProjectOutputs() {
  const generativeOutputs = (state.renderJobs || [])
    .filter((job) => job.output_video_path)
    .map((job) => {
      const episode = state.episodes.find((item) => item.episode_id === job.episode_id);
      return {
        kind: "render",
        id: job.render_job_id,
        title: episode?.title || "Rendered clip",
        subtitle: humanizeRecipeFamily(recipeForProject(state.selectedProject)),
        path: job.output_video_path,
        createdAt: job.updated_at || job.created_at || "",
        cost: job.actual_cost_usd || job.estimated_cost_usd || 0,
      };
    });

  const remixOutputs = (state.clipJobs || []).flatMap((job) => {
    const renderedOutputs = Array.isArray(job.metadata?.rendered_outputs) ? job.metadata.rendered_outputs : [];
    if (renderedOutputs.length) {
      return renderedOutputs
        .filter((output) => output?.path)
        .map((output, index) => ({
          kind: "remix",
          id: output.output_id || `${job.clip_job_id}:${index}`,
          title: output.title || `Clip export ${index + 1}`,
          subtitle: output.source_title || job.clip_job_id,
          path: output.path,
          createdAt: job.updated_at || job.created_at || "",
          cost: 0,
        }));
    }
    return (job.output_video_paths || []).map((path, index) => ({
      kind: "remix",
      id: `${job.clip_job_id}:${index}`,
      title: `Clip export ${index + 1}`,
      subtitle: job.clip_job_id,
      path,
      createdAt: job.updated_at || job.created_at || "",
      cost: 0,
    }));
  });

  return [...generativeOutputs, ...remixOutputs].sort((a, b) =>
    String(b.createdAt || "").localeCompare(String(a.createdAt || ""))
  );
}

function collectPublishableOutputs() {
  return collectProjectOutputs().map((output) => ({
    ...output,
    label: `${output.title} · ${output.kind === "render" ? "Generative render" : "Clip remix export"}`,
  }));
}

function defaultWorkspaceSectionForCurrentProject() {
  const feature = currentFeatureContext();
  const hasOutputs = collectProjectOutputs().length > 0;
  if (hasOutputs) {
    return "overview";
  }
  if (feature === "clip_remix_studio") {
    return state.sources.length ? "build" : "inputs";
  }
  return state.episodes.length ? "build" : "overview";
}

function renderProjectOutputs() {
  const outputs = collectProjectOutputs();
  els.projectOutputCount.textContent = String(outputs.length);
  if (!outputs.length) {
    els.projectOutputs.innerHTML = `<div class="empty-state">No videos yet. Generate or remix a clip and it will appear here.</div>`;
    return;
  }

  els.projectOutputs.innerHTML = outputs
    .map(
      (output) => `
        <article class="media-card">
          <video class="media-preview" controls preload="metadata" src="${toAssetUrl(output.path)}"></video>
          <div class="media-meta">
            <div class="item-title">
              <strong>${escapeHtml(output.title)}</strong>
              <span class="pill muted">${escapeHtml(output.kind === "render" ? "generated" : "short export")}</span>
            </div>
            <p class="media-subtitle">${escapeHtml(output.subtitle)}</p>
            <div class="tag-row">
              <span class="pill muted">${escapeHtml(output.id)}</span>
              ${output.cost ? `<span class="pill muted">${formatCurrency(output.cost)}</span>` : ""}
            </div>
            <a class="ghost-button media-link" href="${toAssetUrl(output.path)}" target="_blank" rel="noreferrer">Open video</a>
          </div>
        </article>
      `
    )
    .join("");
}

function renderGlobalOutputs() {
  const outputs = state.globalOutputs || [];
  els.globalOutputCount.textContent = String(outputs.length);
  if (!outputs.length) {
    els.globalOutputs.innerHTML = `<div class="empty-state">No finished clips yet.</div>`;
    return;
  }
  els.globalOutputs.innerHTML = outputs
    .map(
      (output) => `
        <article class="media-card">
          <video class="media-preview" src="${toAssetUrl(output.path)}" controls playsinline preload="metadata"></video>
          <div class="media-meta">
            <div class="item-title">
              <strong>${escapeHtml(output.title)}</strong>
              <span class="pill muted">${escapeHtml(output.origin_type || output.kind)}</span>
            </div>
            <p class="media-subtitle">${escapeHtml(output.project_name || output.subtitle || "")}</p>
            <div class="tag-row">
              <span class="pill muted">${escapeHtml(output.output_id)}</span>
              ${output.cost_usd ? `<span class="pill muted">${formatCurrency(output.cost_usd)}</span>` : ""}
            </div>
            <a class="ghost-button media-link" href="${toAssetUrl(output.path)}" target="_blank" rel="noreferrer">Open video</a>
          </div>
        </article>
      `
    )
    .join("");
}

function renderAssets() {
  els.assetCount.textContent = String(state.assets.length);
  if (!state.assets.length) {
    els.assetList.innerHTML = `<div class="empty-state">No uploaded assets yet.</div>`;
  } else {
    els.assetList.innerHTML = state.assets
      .map(
        (asset) => `
          <div class="data-card">
            <div class="item-title">
              <strong>${escapeHtml(asset.label)}</strong>
              <span class="pill muted">${escapeHtml(asset.kind)}</span>
            </div>
            <div><a href="${toAssetUrl(asset.path)}" target="_blank" rel="noreferrer">${escapeHtml(asset.original_filename)}</a></div>
            <div class="tag-row">
              <span class="pill muted">${escapeHtml(asset.asset_id)}</span>
            </div>
          </div>
        `
      )
      .join("");
  }

  populateSelect(els.createSourceForm.asset_id, state.assets, "asset_id", "label", "Choose an uploaded asset");
}

function renderSources() {
  els.sourceCount.textContent = String(state.sources.length);
  if (!state.sources.length) {
    els.sourceList.innerHTML = `<div class="empty-state">No sources attached yet.</div>`;
  } else {
    els.sourceList.innerHTML = state.sources
      .map(
        (source) => `
          <div class="data-card">
            <div class="item-title">
              <strong>${escapeHtml(source.title)}</strong>
              <span class="pill muted">${escapeHtml(source.kind)}</span>
            </div>
            <div>${
              source.source_url
                ? escapeHtml(source.source_url)
                : `<a href="${toAssetUrl(source.local_media_path)}" target="_blank" rel="noreferrer">${escapeHtml(
                    source.local_media_path || "Local upload"
                  )}</a>`
            }</div>
            <div class="tag-row">
              ${source.duration_seconds ? `<span class="pill muted">${Number(source.duration_seconds).toFixed(1)}s</span>` : ""}
              <span class="pill muted">${escapeHtml(source.source_id)}</span>
            </div>
          </div>
        `
      )
      .join("");
  }

  populateSelect(els.analyzeClipJobForm.source_id, state.sources, "source_id", "title", "Choose a source");
  const sourceSelect = els.analyzeClipJobForm?.source_id;
  if (sourceSelect && !sourceSelect.value && state.sources.length === 1) {
    sourceSelect.value = state.sources[0].source_id;
  }
}

function renderIdeas() {
  els.ideaCount.textContent = String(state.ideas.length);
  if (!state.ideas.length) {
    els.ideaList.innerHTML = `<div class="empty-state">No ideas yet.</div>`;
  } else {
    els.ideaList.innerHTML = state.ideas
      .map((idea) => {
        const active = idea.idea_id === state.selectedIdeaId;
        return `
          <label class="idea-card">
            <div class="item-title">
              <strong>${escapeHtml(idea.title)}</strong>
              <input type="radio" name="ideaSelect" value="${idea.idea_id}" ${active ? "checked" : ""} />
            </div>
            <div>${escapeHtml(idea.hook)}</div>
            <div class="tag-row">
              <span class="pill muted">${escapeHtml(idea.tone_mode)}</span>
              <span class="pill muted">${escapeHtml(idea.duration_band)}</span>
              <span class="pill muted">${escapeHtml(idea.hook_style)}</span>
            </div>
          </label>
        `;
      })
      .join("");
    for (const radio of els.ideaList.querySelectorAll('input[name="ideaSelect"]')) {
      radio.addEventListener("change", (event) => {
        state.selectedIdeaId = event.target.value;
        syncFormDefaults();
      });
    }
  }
  populateSelect(els.createEpisodeForm.idea_id, state.ideas, "idea_id", "title", "Pick an idea");
}

function renderEpisodes() {
  els.episodeCount.textContent = String(state.episodes.length);
  if (!state.episodes.length) {
    els.episodeList.innerHTML = `<div class="empty-state">No episodes yet.</div>`;
  } else {
    els.episodeList.innerHTML = state.episodes
      .map((episode) => {
        const active = episode.episode_id === state.selectedEpisodeId;
        return `
          <label class="episode-card">
            <div class="item-title">
              <strong>${escapeHtml(episode.title)}</strong>
              <input type="radio" name="episodeSelect" value="${episode.episode_id}" ${active ? "checked" : ""} />
            </div>
            <div>${escapeHtml(episode.hook)}</div>
            <div class="tag-row">
              <span class="pill muted">${escapeHtml(episode.visual_mode)}</span>
              <span class="pill muted">${escapeHtml(episode.visual_style)}</span>
            </div>
          </label>
        `;
      })
      .join("");
    for (const radio of els.episodeList.querySelectorAll('input[name="episodeSelect"]')) {
      radio.addEventListener("change", async (event) => {
        state.selectedEpisodeId = event.target.value;
        state.latestRenderJob = await safeApi(`/api/episodes/${state.selectedEpisodeId}/render-jobs/latest`);
        renderRenderJob();
        syncFormDefaults();
      });
    }
  }
  populateSelect(els.renderEpisodeForm.episode_id, state.episodes, "episode_id", "title", "Choose an episode");
}

function renderClipJobs() {
  els.clipJobCount.textContent = String(state.clipJobs.length);
  if (!state.clipJobs.length) {
    els.clipJobList.innerHTML = `<div class="empty-state">No clip analysis jobs yet.</div>`;
    els.clipJobDetails.innerHTML = "Select a clip job to approve candidates and render exports.";
    return;
  }

  els.clipJobList.innerHTML = state.clipJobs
    .map((job) => {
      const active = job.clip_job_id === state.selectedClipJobId;
      return `
        <button type="button" class="job-card ${active ? "is-active" : ""}" data-clip-job-id="${job.clip_job_id}">
          <div class="item-title">
            <strong>${escapeHtml(job.clip_job_id)}</strong>
            <span class="pill muted">${escapeHtml(job.state)}</span>
          </div>
          <div>${displayText(clipJobCardSummary(job))}</div>
          <div class="tag-row">
            <span class="pill muted">${job.candidates?.length || 0} candidates</span>
            <span class="pill muted">${job.output_video_paths?.length || 0} exports</span>
          </div>
        </button>
      `;
    })
    .join("");
  for (const button of els.clipJobList.querySelectorAll("[data-clip-job-id]")) {
    button.addEventListener("click", () => {
      state.selectedClipJobId = button.dataset.clipJobId;
      renderClipJobDetails();
    });
  }
  renderClipJobDetails();
  renderProjectOutputs();
}

function renderClipJobDetails() {
  const job = state.clipJobs.find((item) => item.clip_job_id === state.selectedClipJobId);
  if (!job) {
    els.clipJobDetails.innerHTML = "Select a clip job to approve candidates and render exports.";
    stopClipJobAutoRefresh();
    return;
  }

  scheduleClipJobAutoRefresh(job);
  const renderProgress = job.metadata?.render_progress || {};
  const totalExports = Number(renderProgress.total_exports || job.approved_candidate_ids?.length || 0);
  const completedExports = Number(renderProgress.completed_exports || job.output_video_paths?.length || 0);
  const currentCandidateId = renderProgress.current_candidate_id || null;
  const currentCandidate = currentCandidateId
    ? (job.candidates || []).find((candidate) => candidate.candidate_id === currentCandidateId)
    : null;
  const progressSummary =
    job.state === "rendering"
      ? `Rendering ${completedExports}/${totalExports || "?"} approved exports${currentCandidate ? ` · working on ${decodeHtmlEntities(currentCandidate.title)}` : ""}`
      : job.state === "succeeded"
        ? `Rendered ${job.output_video_paths?.length || 0} exports.`
        : job.state === "failed"
          ? `Render failed${job.error ? ` · ${job.error}` : ""}`
          : `Approved ${job.approved_candidate_ids?.length || 0} candidate${job.approved_candidate_ids?.length === 1 ? "" : "s"}.`;
  const isConsecutiveMode = job.metadata?.analysis_config?.analysis_mode === "consecutive_parts";

  const candidateCards = (job.candidates || [])
    .map((candidate) => {
      const checked = (job.approved_candidate_ids || []).includes(candidate.candidate_id);
      const disabled = job.state === "rendering" ? "disabled" : "";
      return `
        <label class="candidate-card ${checked ? "is-selected" : ""}">
          <div class="candidate-card-header">
            <div class="candidate-card-copy">
              <strong class="candidate-card-title">${displayText(candidate.title)}</strong>
              <p class="candidate-card-reason">${displayText(candidate.hook_reason)}</p>
            </div>
            <span class="candidate-checkbox">
              <input type="checkbox" value="${candidate.candidate_id}" ${checked ? "checked" : ""} ${disabled} />
            </span>
          </div>
          <div class="tag-row">
          <span class="pill muted">${escapeHtml(candidate.vertical_strategy)}</span>
          <span class="pill muted">${escapeHtml(candidate.subtitle_strategy)}</span>
          <span class="pill muted">${formatClipRange(candidate.start_seconds, candidate.end_seconds)}</span>
          <span class="pill muted">${formatDuration(candidate.end_seconds - candidate.start_seconds)} clip</span>
          <span class="pill muted">score ${candidate.score}</span>
        </div>
          ${candidate.transcript_excerpt ? `<details><summary>Transcript excerpt</summary><pre>${displayText(candidate.transcript_excerpt)}</pre></details>` : ""}
        </label>
      `;
    })
    .join("");

  const renderedOutputs = Array.isArray(job.metadata?.rendered_outputs) ? job.metadata.rendered_outputs : [];
  const outputs = (renderedOutputs.length ? renderedOutputs : (job.output_video_paths || []).map((path, index) => ({ title: `Export ${index + 1}`, path })))
    .map(
      (output) =>
        `<li><strong>${escapeHtml(output.title || "Export")}</strong> · <a href="${toAssetUrl(output.path)}" target="_blank" rel="noreferrer">${escapeHtml(output.path)}</a></li>`
    )
    .join("");

  els.clipJobDetails.innerHTML = `
    <div class="block-head">
      <span>Clip job review</span>
      <span class="pill accent">${escapeHtml(job.state)}</span>
    </div>
    <div class="data-card">
      <strong>What is happening now</strong>
      <p>${escapeHtml(progressSummary)}</p>
      ${
        job.state === "rendering"
          ? `<p>This panel refreshes automatically while export rendering is in progress.</p>`
          : ""
      }
    </div>
    <div class="candidate-actions">
      <button id="approveClipCandidatesButton" class="secondary-button" type="button" ${job.state === "rendering" ? "disabled" : ""}>${isConsecutiveMode ? "Approve selected parts" : "Approve selected candidates"}</button>
      <button id="renderClipCandidatesButton" class="primary-button" type="button" ${job.state === "rendering" ? "disabled" : ""}>
        ${job.state === "rendering" ? "Rendering shorts..." : isConsecutiveMode ? "Render approved parts" : "Render approved shorts"}
      </button>
      <button id="refreshClipJobButton" class="ghost-button" type="button">Refresh status</button>
    </div>
    <div class="stack-list">${candidateCards}</div>
    ${outputs ? `<details><summary>Rendered outputs</summary><ul>${outputs}</ul></details>` : ""}
    <details><summary>Analysis notes</summary><pre>${escapeHtml(JSON.stringify(job.analysis_notes || [], null, 2))}</pre></details>
  `;

  document.getElementById("approveClipCandidatesButton").addEventListener("click", () => onApproveClipJob(job.clip_job_id));
  document.getElementById("renderClipCandidatesButton").addEventListener("click", () => onRenderClipJob(job.clip_job_id));
  document.getElementById("refreshClipJobButton").addEventListener("click", () => refreshClipJobStatus({ showSuccessToast: true }));
}

function renderRenderJob() {
  const job = state.latestRenderJob;
  if (!job) {
    els.renderSummary.innerHTML =
      "No render job loaded yet. Choose an episode and start a render review when you are ready.";
    els.promptPacket.innerHTML = "";
    syncRenderControls(null);
    stopRenderAutoRefresh();
    renderProjectOutputs();
    return;
  }

  const manifest = job.asset_manifest || {};
  const promptPacket = manifest.prompt_packet || [];
  const blockedUnits = manifest.blocked_units || {};
  const taskCards = (job.provider_tasks || [])
    .slice()
    .reverse()
    .slice(0, 10)
    .map(
      (task) => `
        <article class="task-card ${taskCardTone(task)}">
          <div class="task-card-head">
            <strong>${escapeHtml(task.task_kind || "provider_task")}</strong>
            <span class="pill muted">${escapeHtml(task.state || "unknown")}</span>
          </div>
          <div class="task-card-meta">
            <span>${escapeHtml(task.provider_name || "provider")}</span>
            ${task.model_name ? `<span>${escapeHtml(task.model_name)}</span>` : ""}
            ${task.metadata?.unit_id ? `<span>${escapeHtml(task.metadata.unit_id)}</span>` : ""}
          </div>
          ${
            task.error || task.metadata?.error || task.metadata?.fallback_error
              ? `<p class="task-card-error">${escapeHtml(task.error || task.metadata?.error || task.metadata?.fallback_error)}</p>`
              : ""
          }
        </article>
      `
    )
    .join("");

  els.renderSummary.innerHTML = `
    <div class="meta-grid">
      <div class="meta-item"><span>Now</span><strong>${escapeHtml(renderStateHeadline(job))}</strong></div>
      <div class="meta-item"><span>Current step</span><strong>${escapeHtml(humanizeRenderPhase(job.phase))}</strong></div>
      <div class="meta-item"><span>Next actor</span><strong>${escapeHtml(nextActorForRenderJob(job))}</strong></div>
      <div class="meta-item"><span>Estimated spend</span><strong>${formatCurrency(job.estimated_cost_usd || 0)}</strong></div>
    </div>
    <div class="data-card render-status-card">
      <div class="render-status-head">
        <strong>What happens now</strong>
        <span class="pill ${renderStatusPillClass(job)}">${escapeHtml(renderStatusBadge(job))}</span>
      </div>
      <p>${escapeHtml(nextActionForRenderJob(job))}</p>
      <div class="tag-row">
        <span class="pill muted">Provider: ${escapeHtml(job.provider_name || "unknown")}</span>
        <span class="pill muted">Job: ${escapeHtml(job.render_job_id)}</span>
        ${
          shouldAutoRefreshRender(job)
            ? `<span class="pill accent">Auto-updating every ${Math.round(RENDER_AUTO_POLL_MS / 1000)}s</span>`
            : ""
        }
      </div>
    </div>
    ${
      job.error
        ? `<div class="data-card error-card"><strong>Render error</strong><p>${escapeHtml(job.error)}</p></div>`
        : ""
    }
    ${
      Object.keys(blockedUnits).length
        ? `<div class="data-card error-card">
            <strong>Blocked shot units</strong>
            <ul class="render-log">
              ${Object.entries(blockedUnits)
                .map(([unitId, reason]) => `<li><strong>${escapeHtml(unitId)}</strong><span>${escapeHtml(String(reason))}</span></li>`)
                .join("")}
            </ul>
          </div>`
        : ""
    }
    <details class="details-card">
      <summary>Recent render events</summary>
      ${
        (job.decision_log || []).length
          ? `<ul class="render-log">
              ${(job.decision_log || [])
                .slice()
                .reverse()
                .slice(0, 8)
                .map((line) => `<li><span>${escapeHtml(line)}</span></li>`)
                .join("")}
            </ul>`
          : "<p>No render events yet.</p>"
      }
    </details>
    ${
      taskCards
        ? `<details class="details-card">
            <summary>Provider activity</summary>
            <div class="task-grid">${taskCards}</div>
          </details>`
        : ""
    }
    ${
      manifest.paper_cut_path
        ? `<div class="data-card"><strong>Paper cut</strong><p><a href="${toAssetUrl(manifest.paper_cut_path)}" target="_blank" rel="noreferrer">${escapeHtml(manifest.paper_cut_path)}</a></p></div>`
        : ""
    }
    ${
      job.output_video_path
        ? `<div class="data-card"><strong>Final output</strong><p><a href="${toAssetUrl(job.output_video_path)}" target="_blank" rel="noreferrer">${escapeHtml(job.output_video_path)}</a></p></div>`
        : ""
    }
  `;

  els.promptPacket.innerHTML = promptPacket
    .map(
      (entry) => `
        <article class="packet-card">
          <div class="packet-header">
            <strong class="packet-role">${escapeHtml(entry.shot_role || entry.unit_id)}</strong>
            <span class="pill muted packet-model">${escapeHtml(entry.video_model_name || "n/a")}</span>
          </div>
          <p class="packet-line">${escapeHtml(entry.spoken_line || entry.silence_rule || "Silent beat")}</p>
          <div class="tag-row packet-tags">
            <span class="pill muted">${escapeHtml(entry.active_speaker || "no speaker")}</span>
            <span class="pill muted">${formatCurrency((entry.estimated_preview_cost_usd || 0) + (entry.estimated_final_cost_usd || 0))}</span>
          </div>
          <details>
            <summary>Still prompt</summary>
            <pre>${escapeHtml(entry.still_prompt || "")}</pre>
          </details>
          <details>
            <summary>Video prompt</summary>
            <pre>${escapeHtml(entry.video_prompt || "")}</pre>
          </details>
        </article>
      `
    )
    .join("");
  syncRenderControls(job);
  scheduleRenderAutoRefresh(job);
  renderProjectOutputs();
}

function renderPublishQueue() {
  if (!state.publishJobs.length) {
    els.publishQueue.innerHTML =
      "No publish jobs yet. Render a clip, log into the uploader, then queue it here for TikTok upload.";
    return;
  }
  els.publishQueue.innerHTML = state.publishJobs
    .map((job) => {
      const optionSummary = describeTikTokUploadOptions(job.metadata?.upload_options || {}, job.scheduled_at);
      return `
        <div class="job-card">
          <div class="item-title">
            <strong>${escapeHtml(job.output_title || job.provider_name)}</strong>
            <span class="pill muted">${escapeHtml(job.state)}</span>
          </div>
          <div class="media-subtitle">${escapeHtml(job.output_kind || "output")} · ${escapeHtml(job.provider_name)}</div>
          <div>${escapeHtml(job.caption || "No caption")}</div>
          <div class="tag-row">
            <span class="pill muted">${escapeHtml(job.publish_job_id)}</span>
            <span class="pill muted">${escapeHtml(job.platform || "tiktok")}</span>
            ${job.metadata?.status ? `<span class="pill muted">${escapeHtml(job.metadata.status)}</span>` : ""}
          </div>
          ${optionSummary.length ? `<div class="tag-row">${optionSummary.map((item) => `<span class="pill muted">${escapeHtml(item)}</span>`).join("")}</div>` : ""}
          ${job.error ? `<div class="empty-state error-state">${escapeHtml(job.error)}</div>` : ""}
          ${
            job.metadata?.login_hint
              ? `<details><summary>Login command</summary><pre>${escapeHtml(job.metadata.login_hint)}</pre></details>`
              : ""
          }
          <div class="inline-actions">
            <button class="ghost-button" type="button" data-refresh-publish-job="${escapeHtml(job.publish_job_id)}">Refresh job</button>
          </div>
        </div>
      `;
    })
    .join("");
}

function renderTikTokUploaderStatus() {
  const status = state.tiktokUploaderStatus;
  if (!status) {
    els.tiktokUploaderStatus.innerHTML = "TikTok uploader status is unavailable.";
    els.startTikTokLoginButton.disabled = true;
    els.refreshTikTokUploaderButton.disabled = false;
    return;
  }

  const badgeClass =
    status.status === "ready" ? "success" : status.status === "login_required" ? "warning" : "muted";
  const headline =
    status.status === "ready"
      ? "Uploader is ready."
      : status.status === "login_required"
        ? "TikTok login is required before upload."
        : "Uploader is not configured correctly.";
  const savedSessions = Array.isArray(status.saved_sessions) ? status.saved_sessions : [];

  els.tiktokUploaderStatus.innerHTML = `
    <div class="item-title">
      <strong>${escapeHtml(headline)}</strong>
      <span class="pill ${badgeClass}">${escapeHtml(status.status || "unknown")}</span>
    </div>
    <div class="tag-row">
      <span class="pill muted">${escapeHtml(status.provider || "tiktok_requests_uploader")}</span>
      <span class="pill muted">${escapeHtml(status.username || "no account alias")}</span>
      <span class="pill muted">${status.has_saved_session ? "saved session found" : "no saved session"}</span>
      <span class="pill muted">${savedSessions.length} saved alias${savedSessions.length === 1 ? "" : "es"}</span>
    </div>
    <div class="empty-state">TikTok schedules must be 20 minutes to 10 days out. Private visibility cannot be scheduled.</div>
    ${status.error ? `<div class="empty-state error-state">${escapeHtml(status.error)}</div>` : ""}
    ${
      savedSessions.length
        ? `<details><summary>Saved TikTok aliases</summary><pre>${escapeHtml(savedSessions.join("\n"))}</pre></details>`
        : ""
    }
    ${
      status.login_hint
        ? `<details><summary>Login command</summary><pre>${escapeHtml(status.login_hint)}</pre></details>`
        : ""
    }
  `;

  els.startTikTokLoginButton.disabled = !status.configured;
  els.refreshTikTokUploaderButton.disabled = false;
  syncPublishFormDefaults();
}

function renderGlobalPublishQueue() {
  const publishJobs = state.globalPublishJobs || [];
  els.globalPublishCount.textContent = String(publishJobs.length);
  if (!publishJobs.length) {
    els.globalPublishQueue.innerHTML = `<div class="empty-state">No queued publish jobs yet.</div>`;
    return;
  }
  els.globalPublishQueue.innerHTML = publishJobs
    .map(
      (job) => `
        <div class="job-card">
          <div class="item-title">
            <strong>${escapeHtml(job.output_title || job.episode_title || job.project_name)}</strong>
            <span class="pill muted">${escapeHtml(job.state)}</span>
          </div>
          <div>${escapeHtml(job.project_name || "")}</div>
          <div class="tag-row">
            <span class="pill muted">${escapeHtml(job.publish_job_id)}</span>
            <span class="pill muted">${escapeHtml(job.platform || "tiktok")}</span>
            ${job.output_kind ? `<span class="pill muted">${escapeHtml(job.output_kind)}</span>` : ""}
          </div>
        </div>
      `
    )
    .join("");
}

function syncFormDefaults() {
  if (state.selectedProject) {
    els.recipeFamilySelect.value = recipeForProject(state.selectedProject);
    const remixDefaults = state.recipe?.model_defaults?.clip_remix_defaults || {};
    if (els.briefForm.clip_remix_analysis_mode) {
      els.briefForm.clip_remix_analysis_mode.value = remixDefaults.analysis_mode || "viral_intelligence";
      els.briefForm.clip_remix_framing_mode.value = remixDefaults.framing_mode || "auto";
      els.briefForm.clip_remix_subtitle_preset.value = remixDefaults.subtitle_preset || "clean";
    }
    if (els.analyzeClipJobForm.analysis_mode) {
      els.analyzeClipJobForm.analysis_mode.value = remixDefaults.analysis_mode || "viral_intelligence";
      els.analyzeClipJobForm.framing_mode.value = remixDefaults.framing_mode || "auto";
      els.analyzeClipJobForm.subtitle_preset.value = remixDefaults.subtitle_preset || "clean";
    }
  }
  syncStudioMode();
  setSelectedOption(els.createEpisodeForm.idea_id, state.selectedIdeaId);
  setSelectedOption(els.renderEpisodeForm.episode_id, state.selectedEpisodeId);
  syncPublishFormDefaults();
}

function syncPublishFormDefaults() {
  const form = els.publishEpisodeForm;
  if (!form) {
    return;
  }
  const outputs = collectPublishableOutputs();
  const currentValue = form.output_id?.value || "";
  populateSelect(form.output_id, outputs, "id", "label", "Choose a finished clip");
  if (currentValue && outputs.some((output) => output.id === currentValue)) {
    form.output_id.value = currentValue;
  } else if (outputs.length === 1) {
    form.output_id.value = outputs[0].id;
  } else if (!form.output_id.value && outputs.length) {
    form.output_id.value = outputs[0].id;
  }
  if (!form.dataset.defaultsApplied) {
    form.tiktok_visibility.value = "public";
    form.tiktok_allow_comment.checked = true;
    form.tiktok_allow_duet.checked = false;
    form.tiktok_allow_stitch.checked = false;
    form.tiktok_brand_organic.checked = false;
    form.tiktok_branded_content.checked = false;
    form.tiktok_ai_label.checked = false;
    form.dataset.defaultsApplied = "1";
  }
  populateTikTokAccountSelect();
}

async function onCreateProjectFromBrief(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  try {
    const route = currentRouteConfig();
    const payload = {
      name: form.get("name"),
      master_brief: form.get("master_brief"),
      reference_urls: parseTextareaLines(form.get("reference_urls")),
      feature_defaults: {},
      attachment_asset_ids: [],
      overrides: {},
      initial_idea_count: 4,
    };
    const endpoint =
      route.kind === "series"
        ? "/api/shows/from-brief"
        : route.kind === "meme"
          ? "/api/meme-labs/from-brief"
          : "/api/shows/from-brief";
    const result = await api(endpoint, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    state.selectedProjectId = result.project.project_id;
    event.currentTarget.reset();
    syncStudioMode();
    const createdLabel = route.kind === "meme" ? "meme lab" : "show";
    showToast(`Created ${createdLabel}: ${result.project.name}.`);
    await loadProjects();
    syncProjectCreationVisibility();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onCreateDirectCutSession(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  const hasFile = form.get("file") instanceof File && form.get("file").size > 0;
  const hasYoutube = Boolean(String(form.get("youtube_url") || "").trim());
  if (!hasFile) {
    form.delete("file");
  }
  if (!hasFile && !hasYoutube) {
    showToast("Add a source file or YouTube URL first.", true);
    return;
  }
  try {
    state.latestRenderJob = null;
    const result = await api("/api/remix/sessions", {
      method: "POST",
      body: form,
    });
    state.selectedProjectId = result.session.project_id;
    showToast("Source session created. Review candidate clips next.");
    await loadProjects();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onRefineBrief(event) {
  event.preventDefault();
  if (!state.selectedProjectId) {
    showToast("Select an item in this workspace first.", true);
    return;
  }
  const form = new FormData(event.currentTarget);
  try {
    await api(`/api/projects/${state.selectedProjectId}/briefs/refine`, {
      method: "POST",
      body: JSON.stringify({
        master_brief: form.get("master_brief"),
        reference_urls: parseTextareaLines(form.get("reference_urls")),
        attachment_asset_ids: state.assets.map((asset) => asset.asset_id),
        note: form.get("note") || null,
        regenerate_ideas: Boolean(form.get("regenerate_ideas")),
        initial_idea_count: 4,
      }),
    });
    const route = currentRouteConfig();
    showToast(
      route.kind === "meme"
        ? "Meme brief updated."
        : route.kind === "remix"
          ? "Remix guidance updated."
          : "Show brief updated."
    );
    await reloadSelectedProject();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onUploadAsset(event) {
  event.preventDefault();
  if (!state.selectedProjectId) {
    showToast("Create or select an item in this workspace first.", true);
    return;
  }
  const formElement = event.currentTarget;
  const form = new FormData(formElement);
  try {
    await api(`/api/projects/${state.selectedProjectId}/assets/upload`, {
      method: "POST",
      body: form,
    });
    formElement.reset();
    showToast("Asset uploaded.");
    await reloadSelectedProject();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onCreateSource(event) {
  event.preventDefault();
  if (!state.selectedProjectId) {
    showToast("Select a clip remix session first.", true);
    return;
  }
  const form = new FormData(event.currentTarget);
  try {
    await api(`/api/projects/${state.selectedProjectId}/sources`, {
      method: "POST",
      body: JSON.stringify({
        title: form.get("title"),
        rights_confirmed: Boolean(form.get("rights_confirmed")),
        asset_id: form.get("asset_id") || null,
        youtube_url: form.get("youtube_url") || null,
      }),
    });
    event.currentTarget.reset();
    showToast("Source added.");
    await reloadSelectedProject();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onGenerateIdeas(event) {
  event.preventDefault();
  if (!state.selectedProjectId) {
    showToast("Select a show or meme lab first.", true);
    return;
  }
  const form = new FormData(event.currentTarget);
  try {
    await api(`/api/projects/${state.selectedProjectId}/ideas/generate`, {
      method: "POST",
      body: JSON.stringify({ count: Number(form.get("count") || 4) }),
    });
    showToast("Ideas generated.");
    await reloadSelectedProject();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onCreateEpisode(event) {
  event.preventDefault();
  if (!state.selectedProjectId) {
    showToast("Select a show or meme lab first.", true);
    return;
  }
  const form = new FormData(event.currentTarget);
  try {
    const route = currentRouteConfig();
    const endpoint =
      route.kind === "series"
        ? `/api/shows/${state.selectedProjectId}/episodes`
        : route.kind === "meme"
          ? `/api/meme-labs/${state.selectedProjectId}/drafts`
          : `/api/projects/${state.selectedProjectId}/episodes/create`;
    const result = await api(endpoint, {
      method: "POST",
      body: JSON.stringify({
        idea_id: form.get("idea_id") || null,
        visual_mode: form.get("visual_mode") || null,
      }),
    });
    state.selectedEpisodeId = result.episode_id;
    showToast(route.kind === "meme" ? "Draft created." : "Episode created.");
    await reloadSelectedProject();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onAnalyzeClipSource(event) {
  event.preventDefault();
  if (!state.selectedProjectId) {
    showToast("Select a clip remix session first.", true);
    return;
  }
  const form = new FormData(event.currentTarget);
  const selectedSourceId = String(form.get("source_id") || "").trim() || state.sources[0]?.source_id || "";
  if (!selectedSourceId) {
    showToast("Add or choose a source first.", true);
    return;
  }
  try {
    const job = await api(`/api/projects/${state.selectedProjectId}/clip-jobs/analyze`, {
      method: "POST",
      body: JSON.stringify({
        source_id: selectedSourceId,
        preferred_clip_count: Number(form.get("preferred_clip_count") || 5),
        analysis_mode: form.get("analysis_mode") || "viral_intelligence",
        framing_mode: form.get("framing_mode") || "auto",
        subtitle_preset: form.get("subtitle_preset") || "clean",
        min_clip_seconds: Number(form.get("min_clip_seconds") || 10),
        max_clip_seconds: Number(form.get("max_clip_seconds") || 24),
      }),
    });
    state.selectedClipJobId = job.clip_job_id;
    showToast("Clip analysis completed.");
    await reloadSelectedProject();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onApproveClipJob(clipJobId) {
  const wrapper = els.clipJobDetails;
  const checked = Array.from(wrapper.querySelectorAll('input[type="checkbox"]:checked')).map((input) => input.value);
  try {
    await api(`/api/clip-jobs/${clipJobId}/approve`, {
      method: "POST",
      body: JSON.stringify({ candidate_ids: checked }),
    });
    showToast("Approved selected clip candidates.");
    await reloadSelectedProject();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onRenderClipJob(clipJobId) {
  try {
    state.clipJobRenderInFlightId = clipJobId;
    const existingJob = state.clipJobs.find((job) => job.clip_job_id === clipJobId);
    if (existingJob) {
      existingJob.state = "rendering";
      existingJob.status = "running";
      existingJob.analysis_notes = [
        ...(existingJob.analysis_notes || []),
        "Starting clip export render.",
      ];
      renderClipJobs();
    }
    scheduleClipJobAutoRefresh(existingJob || { clip_job_id: clipJobId, state: "rendering" });
    showToast("Clip export rendering started. This panel will update automatically.");
    await api(`/api/clip-jobs/${clipJobId}/render`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    showToast("Rendered approved clip exports.");
    await reloadSelectedProject();
    navigateTo("/outputs");
  } catch (error) {
    showToast(error.message, true);
  } finally {
    state.clipJobRenderInFlightId = null;
    await refreshClipJobStatus({ silent: true }).catch(() => {});
  }
}

async function refreshClipJobStatus({ silent = false, showSuccessToast = false } = {}) {
  if (!state.selectedProjectId || !state.selectedClipJobId || clipJobRefreshInFlight) {
    return;
  }
  clipJobRefreshInFlight = true;
  try {
    const payload = await api(`/api/projects/${state.selectedProjectId}/clip-jobs`);
    state.clipJobs = payload.clip_jobs || [];
    const activeJob = state.clipJobs.find((job) => job.clip_job_id === state.selectedClipJobId) || null;
    renderClipJobs();
    renderProjectOutputs();
    if (showSuccessToast && !silent) {
      showToast("Clip job status refreshed.");
    }
    if (activeJob?.state === "succeeded" && state.clipJobRenderInFlightId !== activeJob.clip_job_id) {
      stopClipJobAutoRefresh();
    }
  } finally {
    clipJobRefreshInFlight = false;
    const activeJob = state.clipJobs.find((job) => job.clip_job_id === state.selectedClipJobId) || null;
    scheduleClipJobAutoRefresh(activeJob);
  }
}

async function loadGlobalOutputs() {
  try {
    const payload = await api(`/api/outputs?include_dev=${state.developerMode ? "true" : "false"}`);
    state.globalOutputs = payload.outputs || [];
    renderGlobalOutputs();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function loadGlobalPublishQueue() {
  try {
    const payload = await api(`/api/publish-queue?include_dev=${state.developerMode ? "true" : "false"}`);
    state.globalPublishJobs = payload.publish_jobs || [];
    renderGlobalPublishQueue();
  } catch (error) {
    showToast(error.message, true);
  }
}

function onToggleDeveloperMode(event) {
  state.developerMode = Boolean(event.target.checked);
  window.localStorage.setItem("developerMode", state.developerMode ? "1" : "0");
  loadProjects();
  if (isGlobalOutputsRoute()) {
    loadGlobalOutputs();
  }
  if (isGlobalPublishRoute()) {
    loadGlobalPublishQueue();
  }
}

async function onOpenAIConnection() {
  const integration = state.openaiIntegration;
  if (integration?.connected && integration.can_disconnect_locally) {
    const confirmed = window.confirm(
      "Disconnect the locally saved OpenAI key for this app? New episodes will fall back to the template provider unless another OpenAI key source is available."
    );
    if (!confirmed) {
      return;
    }
    try {
      state.openaiIntegration = await api("/api/settings/integrations/openai", {
        method: "DELETE",
        body: JSON.stringify({}),
      });
      renderOpenAIConnectionButton();
      showToast("Disconnected local OpenAI access.");
    } catch (error) {
      showToast(error.message, true);
    }
    return;
  }

  if (integration?.connected) {
    const source = humanizeIntegrationSource(integration.source);
    showToast(`OpenAI is already connected via ${source}.`, false);
    return;
  }

  const apiKey = window.prompt("Paste your OpenAI API key for local use in this app.");
  if (!apiKey) {
    return;
  }

  try {
    state.openaiIntegration = await api("/api/settings/integrations/openai", {
      method: "POST",
      body: JSON.stringify({ api_key: apiKey }),
    });
    renderOpenAIConnectionButton();
    showToast("OpenAI connected. It can now act as the fallback AI text provider.");
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onGeminiConnection() {
  const integration = state.geminiIntegration;
  if (integration?.connected) {
    const confirmed = window.confirm(
      "Disconnect the locally saved Gemini OAuth token for this app? The client JSON will stay saved so you can reconnect quickly later."
    );
    if (!confirmed) {
      return;
    }
    try {
      state.geminiIntegration = await api("/api/settings/integrations/gemini", {
        method: "DELETE",
        body: JSON.stringify({}),
      });
      renderGeminiConnectionButton();
      showToast("Disconnected Gemini OAuth for this workspace.");
    } catch (error) {
      showToast(error.message, true);
    }
    return;
  }

  let activeIntegration = integration;
  if (activeIntegration?.gcloud_available) {
    await startGeminiOauthLogin();
    return;
  }

  if (!activeIntegration?.ready_for_login) {
    if (!els.geminiClientSecretInput) {
      showToast("Gemini file picker is unavailable in this build.", true);
      return;
    }
    els.geminiClientSecretInput.value = "";
    els.geminiClientSecretInput.click();
    return;
  }

  await startGeminiOauthLogin();
}

async function onGeminiClientSecretSelected(event) {
  const file = event.target?.files?.[0];
  if (!file) {
    return;
  }
  try {
    const clientSecretJson = await file.text();
    state.geminiIntegration = await api("/api/settings/integrations/gemini/client-secret", {
      method: "POST",
      body: JSON.stringify({ client_secret_json: clientSecretJson }),
    });
    renderGeminiConnectionButton();
    showToast("Saved the Gemini OAuth client file locally. Starting Google login next.");
    await startGeminiOauthLogin();
  } catch (error) {
    showToast(error.message, true);
  } finally {
    if (els.geminiClientSecretInput) {
      els.geminiClientSecretInput.value = "";
    }
  }
}

async function startGeminiOauthLogin() {
  try {
    const payload = await api("/api/settings/integrations/gemini/login", {
      method: "POST",
      body: JSON.stringify({}),
    });
    state.geminiIntegration = await safeApi("/api/settings/integrations/gemini");
    renderGeminiConnectionButton();
    const surface = payload.launch_mode === "terminal" ? "Terminal window" : "login process";
    let message = `Gemini OAuth login started. Finish Google consent in the ${surface} that opens.`;
    if (payload.launcher_path) {
      message += ` If nothing opens, run ${payload.launcher_path}.`;
    }
    showToast(message);
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onPrepareRenderPlan(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  const episodeId = form.get("episode_id") || state.selectedEpisodeId;
  if (!episodeId) {
    showToast("Choose an episode first.", true);
    return;
  }
  try {
    stopRenderAutoRefresh();
    state.selectedEpisodeId = episodeId;
    state.latestRenderJob = null;
    els.renderSummary.innerHTML = `<div class="data-card"><strong>Preparing render review</strong><p>Building a fresh prompt packet for this episode now.</p></div>`;
    els.promptPacket.innerHTML = "";
    syncRenderControls(null);
    state.latestRenderJob = await api(`/api/episodes/${episodeId}/render`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    upsertRenderJob(state.latestRenderJob);
    showToast("Render review is ready. Check the prompt packet, then click Start preview.");
    renderRenderJob();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onApproveRenderPlan() {
  if (!state.latestRenderJob) {
    showToast("No render job is loaded.", true);
    return;
  }
  try {
    state.latestRenderJob = await api(`/api/render-jobs/${state.latestRenderJob.render_job_id}/approve-plan`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    upsertRenderJob(state.latestRenderJob);
    showToast("Preview started. This panel will update automatically while it runs.");
    renderRenderJob();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onRefreshRender() {
  if (!state.latestRenderJob) {
    showToast("No render job is loaded.", true);
    return;
  }
  try {
    await refreshRenderJob();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onRetryBlockedRender() {
  if (!state.latestRenderJob) {
    showToast("No render job is loaded.", true);
    return;
  }
  try {
    state.latestRenderJob = await api(`/api/render-jobs/${state.latestRenderJob.render_job_id}/retry-blocked`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    upsertRenderJob(state.latestRenderJob);
    showToast("Retrying blocked shot units now.");
    renderRenderJob();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onApprovePreview() {
  if (!state.latestRenderJob) {
    showToast("No render job is loaded.", true);
    return;
  }
  try {
    state.latestRenderJob = await api(`/api/render-jobs/${state.latestRenderJob.render_job_id}/approve-preview`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    upsertRenderJob(state.latestRenderJob);
    showToast("Final render started. This panel will update automatically while it runs.");
    renderRenderJob();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onPublishEpisode(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  const outputId = String(form.get("output_id") || "").trim() || collectPublishableOutputs()[0]?.id || "";
  if (!outputId) {
    showToast("Choose a finished clip first.", true);
    return;
  }
  try {
    const job = await api(`/api/projects/${state.selectedProjectId}/outputs/publish`, {
      method: "POST",
      body: JSON.stringify({
        output_id: outputId,
        caption_override: form.get("caption_override") || null,
        schedule_at: toUtcIsoFromLocalDateTime(String(form.get("schedule_at_local") || "").trim()),
        tiktok_account_alias: selectedTikTokAccountAlias() || null,
        tiktok_visibility: form.get("tiktok_visibility") || "public",
        tiktok_allow_comment: form.get("tiktok_allow_comment") === "on",
        tiktok_allow_duet: form.get("tiktok_allow_duet") === "on",
        tiktok_allow_stitch: form.get("tiktok_allow_stitch") === "on",
        tiktok_brand_organic: form.get("tiktok_brand_organic") === "on",
        tiktok_branded_content: form.get("tiktok_branded_content") === "on",
        tiktok_ai_label: form.get("tiktok_ai_label") === "on",
        tiktok_proxy: form.get("tiktok_proxy") || null,
      }),
    });
    showToast(
      job?.metadata?.status === "uploader_login_required"
        ? "Publish is blocked until you log into TikTok in the uploader."
        : job?.metadata?.status === "uploader_invalid_options"
          ? "TikTok rejected those publish options. Check schedule and visibility."
        : "Publish job queued."
    );
    await reloadSelectedProject();
    await loadTikTokUploaderStatus();
    setWorkspaceSection("publish");
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onPublishQueueClick(event) {
  const button = event.target.closest("[data-refresh-publish-job]");
  if (!button) {
    return;
  }
  const publishJobId = button.getAttribute("data-refresh-publish-job");
  if (!publishJobId) {
    return;
  }
  try {
    await api(`/api/publish-jobs/${publishJobId}/refresh`, { method: "POST" });
    await reloadSelectedProject();
    showToast("Publish job refreshed.");
  } catch (error) {
    showToast(error.message, true);
  }
}

async function loadTikTokUploaderStatus(showSuccessToast = false) {
  try {
    state.tiktokUploaderStatus = await api("/api/settings/integrations/tiktok-uploader");
    renderTikTokUploaderStatus();
    if (showSuccessToast) {
      showToast("TikTok uploader status refreshed.");
    }
  } catch (error) {
    state.tiktokUploaderStatus = null;
    renderTikTokUploaderStatus();
    showToast(error.message, true);
  }
}

async function onStartTikTokUploaderLogin() {
  try {
    const payload = await api("/api/settings/integrations/tiktok-uploader/login", {
      method: "POST",
      body: JSON.stringify({
        username: selectedTikTokAccountAlias() || null,
      }),
    });
    const surface = payload.launch_mode === "terminal" ? "Terminal window" : "login process";
    let message = `TikTok login started for ${payload.username}. Complete it in the ${surface} that opens.`;
    if (payload.launcher_path) {
      message += ` If nothing opens, run the launcher at ${payload.launcher_path}.`;
    }
    showToast(message);
    await loadTikTokUploaderStatus();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onDeleteProject() {
  if (!state.selectedProject) {
    showToast("Select an item in this workspace first.", true);
    return;
  }
  const project = state.selectedProject;
  const route = currentRouteConfig();
  const noun =
    route.kind === "meme"
      ? "meme lab"
      : route.kind === "remix"
        ? "clip remix session"
        : "show";
  const confirmed = window.confirm(
    `Delete this ${noun}, "${project.name}", and its related ideas, drafts, jobs, assets, sources, and outputs? This cannot be undone.`
  );
  if (!confirmed) {
    return;
  }
  try {
    const result = await api(`/api/projects/${project.project_id}`, { method: "DELETE" });
    const deletedName = project.name;
    openProjectCreation();
    await loadProjects();
    const counts = result?.deleted_counts || {};
    showToast(
      `Deleted ${noun} ${deletedName}. Removed ${counts.episodes || 0} drafts, ${counts.render_jobs || 0} renders, and ${counts.project_assets || 0} assets.`
    );
  } catch (error) {
    showToast(error.message, true);
  }
}

function populateSelect(select, items, valueKey, labelKey, placeholder) {
  const selectedValue = select.value;
  select.innerHTML = `<option value="">${escapeHtml(placeholder)}</option>`;
  for (const item of items) {
    const option = document.createElement("option");
    option.value = item[valueKey];
    option.textContent = item[labelKey];
    select.appendChild(option);
  }
  if (items.some((item) => item[valueKey] === selectedValue)) {
    select.value = selectedValue;
  }
}

function syncStudioMode() {
  const route = currentRouteConfig();
  const feature = currentFeatureContext();
  const recipe = currentRecipeContext();
  const meme = recipe === "meme_video";

  els.projectFeatureInput.value = feature;
  els.openHomeView.classList.toggle("is-active", route.kind === "home");
  els.openGenerativeStudio.classList.toggle("is-active", ["generative_home", "series", "meme"].includes(route.kind));
  els.openRemixStudio.classList.toggle("is-active", route.kind === "remix");

  els.chooserGenerativeCard.classList.toggle("hidden", route.kind !== "home");
  els.chooserRemixStudioCard.classList.toggle("hidden", route.kind !== "home");
  els.chooserSeriesCard.classList.toggle("hidden", route.kind !== "generative_home");
  els.chooserMemeCard.classList.toggle("hidden", route.kind !== "generative_home");
  els.chooserRemixCard.classList.add("hidden");
  els.chooserEditorialRemixCard.classList.add("hidden");

  els.recipeFieldLabel.textContent = "Generative format";
  els.recipeFamilySelect.value = normalizeGenerativeRecipe(els.recipeFamilySelect.value);
  els.recipeFamilySelect.disabled = true;
  els.recipeFieldWrapper.classList.add("hidden");
  els.clipRemixSetupFields.classList.add("hidden");

  if (route.kind === "series") {
    els.briefEyebrow.textContent = "3D SERIES SETUP";
    els.briefTitle.textContent = "Create a new show from a master brief";
    els.briefNote.textContent = "Define the show, cast, world, and creative constraints, then let the engine generate episode ideas.";
    els.briefNameLabel.textContent = "Show name";
    els.masterBriefLabel.textContent = "Show brief";
    els.referenceUrlsLabel.textContent = "Reference URLs";
    els.createBriefSubmitButton.textContent = "Create show";
  } else if (route.kind === "meme") {
    els.briefEyebrow.textContent = "MEME LAB SETUP";
    els.briefTitle.textContent = "Create a new meme lab";
    els.briefNote.textContent = "Define the meme system, reference style, and platform behavior you want this lab to produce.";
    els.briefNameLabel.textContent = "Meme lab name";
    els.masterBriefLabel.textContent = "Meme brief";
    els.referenceUrlsLabel.textContent = "Reference URLs";
    els.createBriefSubmitButton.textContent = "Create meme lab";
  } else if (route.kind === "generative_home") {
    els.studioEyebrow.textContent = "GENERATIVE";
    els.studioTitle.textContent = "What kind of generative content do you want to make?";
    els.studioNote.textContent = "Choose the format, then go into its own flow.";
  } else if (route.kind === "remix") {
    els.studioEyebrow.textContent = "CLIP STUDIO";
    els.studioTitle.textContent = "Turn long-form content into viral-ready short clips";
    els.studioNote.textContent = "Start from a long video or YouTube link, let the app find the strongest moments, then approve and export the best shorts.";
  } else {
    els.studioEyebrow.textContent = "START";
    els.studioTitle.textContent = "What do you want to make?";
    els.studioNote.textContent = "Pick the part of the app you want, then choose the specific workflow inside it.";
    els.briefEyebrow.textContent = "WORKSPACE SETUP";
    els.briefTitle.textContent = "Create a new item";
    els.briefNote.textContent = "Choose a workflow from home, then create the item that belongs in that lane.";
    els.briefNameLabel.textContent = "Name";
    els.masterBriefLabel.textContent = "Brief";
    els.referenceUrlsLabel.textContent = "Reference URLs";
    els.createBriefSubmitButton.textContent = "Create";
  }

  els.workspaceEyebrow.textContent = workspaceEyebrowForRoute(route.kind, feature);
  els.workspaceTitle.textContent = state.selectedProject ? state.selectedProject.name : route.title;
  els.developerModeToggle.checked = state.developerMode;
  if (els.startNewProjectButton) {
    els.startNewProjectButton.textContent = newItemLabelForRoute(route.kind);
  }
  if (els.deleteProjectButton) {
    els.deleteProjectButton.textContent = deleteLabelForRoute(route.kind);
  }
  syncProjectCreationVisibility();
  renderGeminiConnectionButton();
  renderOpenAIConnectionButton();
}

function renderGeminiConnectionButton() {
  const headerButton = els.geminiConnectionButton;
  const settingsButton = els.settingsGeminiButton;
  if (!headerButton || !settingsButton) {
    return;
  }
  const integration = state.geminiIntegration;
  const connected = Boolean(integration?.connected);
  headerButton.classList.toggle("is-connected", connected);
  settingsButton.classList.toggle("is-connected", connected);
  if (connected) {
    headerButton.textContent = "Gemini connected";
    headerButton.title = `Gemini OAuth text generation is available. Ideas use ${integration?.idea_model || integration?.model || "the configured model"}, scripts use ${integration?.script_model || integration?.model || "the configured model"}, and captions use ${integration?.publish_model || integration?.model || "the configured model"}.`;
    settingsButton.textContent = "Disconnect Gemini";
    els.settingsGeminiStatus.textContent =
      `Gemini is the preferred AI text engine. Free-tier defaults are tuned so ideas use ${integration?.idea_model || integration?.model || "the configured model"}, scripts use ${integration?.script_model || integration?.model || "the configured model"}, and captions plus publish copy use ${integration?.publish_model || integration?.model || "the configured model"}.`;
    return;
  }
  if (integration?.gcloud_available) {
    headerButton.textContent = "Sign in with Google";
    headerButton.title = "Launch Google sign-in so Gemini can generate all text surfaces.";
    settingsButton.textContent = "Sign in with Google";
    els.settingsGeminiStatus.textContent =
      "Gemini is ready to connect with a normal Google sign-in flow. Click the button below to launch browser login for ideas, scripts, captions, hashtags, and publish copy.";
    return;
  }
  if (integration?.ready_for_login) {
    headerButton.textContent = "Start Gemini login";
    headerButton.title = "Finish Google OAuth so Gemini can generate all text surfaces.";
    settingsButton.textContent = "Start Gemini login";
    els.settingsGeminiStatus.textContent =
      "Your Google OAuth client is saved locally. Start Gemini login to authorize text generation for ideas, scripts, captions, hashtags, and publish copy.";
    return;
  }
  headerButton.textContent = "Connect Gemini";
  headerButton.title = "Choose your Google OAuth desktop client JSON only if Google sign-in is unavailable on this machine.";
  settingsButton.textContent = "Choose client JSON";
  els.settingsGeminiStatus.textContent =
    "Gemini is not connected yet. If direct Google sign-in is unavailable on this machine, choose a Google OAuth desktop client JSON as a fallback.";
}

function renderOpenAIConnectionButton() {
  const integration = state.openaiIntegration;
  const connected = Boolean(integration?.connected);
  const source = integration?.source || "none";
  els.settingsOpenAiButton.classList.toggle("is-connected", connected);
  if (connected) {
    els.settingsOpenAiButton.textContent = integration?.can_disconnect_locally ? "Disconnect local OpenAI key" : "OpenAI available";
    els.settingsOpenAiStatus.textContent =
      `OpenAI text generation is available via ${humanizeIntegrationSource(source)} using ${integration?.model || "the configured model"}. It acts as the fallback if Gemini is not connected.`;
  } else {
    els.settingsOpenAiButton.textContent = "Connect OpenAI";
    els.settingsOpenAiStatus.textContent =
      "No OpenAI key is connected yet. Use the button below if you want an API-key fallback when Gemini OAuth is unavailable.";
  }
}

function setSelectedOption(select, value) {
  if (!select) {
    return;
  }
  if (value && Array.from(select.options).some((option) => option.value === value)) {
    select.value = value;
  }
}

function populateTikTokAccountSelect() {
  const select = els.publishEpisodeForm?.tiktok_account_alias;
  if (!select) {
    return;
  }
  const currentValue = select.value;
  const status = state.tiktokUploaderStatus;
  const savedSessions = Array.isArray(status?.saved_sessions) ? status.saved_sessions : [];
  select.innerHTML = `<option value="">Use configured account</option>`;
  for (const alias of savedSessions) {
    const option = document.createElement("option");
    option.value = alias;
    option.textContent = alias;
    select.appendChild(option);
  }
  if (currentValue && Array.from(select.options).some((option) => option.value === currentValue)) {
    select.value = currentValue;
  }
}

function selectedTikTokAccountAlias() {
  const form = els.publishEpisodeForm;
  if (!form) {
    return "";
  }
  const customAlias = String(form.tiktok_account_alias_custom?.value || "").trim();
  if (customAlias) {
    return customAlias;
  }
  return String(form.tiktok_account_alias?.value || "").trim();
}

function toUtcIsoFromLocalDateTime(value) {
  if (!value) {
    return null;
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return null;
  }
  return date.toISOString();
}

function describeTikTokUploadOptions(options, scheduledAt) {
  if (!options || typeof options !== "object") {
    return [];
  }
  const summary = [];
  if (options.account_alias) {
    summary.push(`alias: ${options.account_alias}`);
  }
  summary.push(options.visibility === "private" ? "private" : "public");
  summary.push(options.allow_comment === false ? "comments off" : "comments on");
  if (options.allow_duet) {
    summary.push("duet on");
  }
  if (options.allow_stitch) {
    summary.push("stitch on");
  }
  if (options.brand_organic) {
    summary.push("brand organic");
  }
  if (options.branded_content) {
    summary.push("branded content");
  }
  if (options.ai_label) {
    summary.push("AI label");
  }
  if (options.proxy) {
    summary.push("proxy");
  }
  if (scheduledAt) {
    summary.push(`scheduled: ${new Date(scheduledAt).toLocaleString()}`);
  }
  return summary;
}

function openProjectCreation() {
  if (!currentRouteUsesProjects()) {
    navigateTo("/");
    return;
  }
  clearSelectedProjectState();
  state.activeWorkspaceSection = "overview";
  renderProjectList();
  resetWorkspace();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function parseTextareaLines(value) {
  return String(value || "")
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function projectFeatureFor(project) {
  return project?.project_feature || (project?.recipe_family === "clip_remix" ? "clip_remix_studio" : "generative_studio");
}

function recipeForProject(project) {
  if (!project) {
    return "series_3d";
  }
  return project.recipe_family || (projectFeatureFor(project) === "clip_remix_studio" ? "clip_remix" : "series_3d");
}

function normalizeGenerativeRecipe(value) {
  if (value === "clip_remix") {
    return "series_3d";
  }
  return value || "series_3d";
}

function currentFeatureContext() {
  if (state.selectedProject) {
    return projectFeatureFor(state.selectedProject);
  }
  return currentRouteConfig().feature || "generative_studio";
}

function currentRecipeContext() {
  if (state.selectedProject) {
    return recipeForProject(state.selectedProject);
  }
  const route = currentRouteConfig();
  if (route.recipe) {
    return route.recipe;
  }
  return normalizeGenerativeRecipe(els.recipeFamilySelect?.value);
}

function humanizeProjectFeature(value) {
  const labels = {
    generative_studio: "Generative Studio",
    clip_remix_studio: "Clip Studio",
  };
  return labels[value] || value || "Unknown";
}

function humanizeRecipeFamily(value) {
  const labels = {
    series_3d: "3D Series",
    clip_remix: "Clip Remix",
    meme_video: "Meme Studio",
  };
  return labels[value] || value || "Unknown";
}

function humanizeClipAnalysisMode(value) {
  const labels = {
    viral_intelligence: "Viral intelligence",
    consecutive_parts: "Consecutive parts",
    hook_first: "Hook-first",
    speaker_turns: "Speaker turns",
    story_beats: "Story beats",
  };
  return labels[value] || value || "Unknown";
}

function decodeHtmlEntities(value) {
  if (value === null || value === undefined) {
    return "";
  }
  const text = String(value);
  if (!text.includes("&")) {
    return text;
  }
  const textarea = document.createElement("textarea");
  textarea.innerHTML = text;
  return textarea.value;
}

function displayText(value) {
  return escapeHtml(decodeHtmlEntities(value));
}

function formatDuration(secondsValue) {
  const totalSeconds = Number(secondsValue || 0);
  if (!Number.isFinite(totalSeconds) || totalSeconds < 0) {
    return "0:00";
  }
  const wholeSeconds = Math.floor(totalSeconds);
  const hours = Math.floor(wholeSeconds / 3600);
  const minutes = Math.floor((wholeSeconds % 3600) / 60);
  const seconds = wholeSeconds % 60;
  if (hours > 0) {
    return `${hours}:${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
  }
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

function formatClipRange(startSeconds, endSeconds) {
  return `${formatDuration(startSeconds)} -> ${formatDuration(endSeconds)}`;
}

function clipJobCardSummary(job) {
  const isConsecutiveMode = job.metadata?.analysis_config?.analysis_mode === "consecutive_parts";
  const unitLabel = isConsecutiveMode ? "part" : "candidate";
  const approvedCount = job.approved_candidate_ids?.length || 0;
  const totalExports = Number(job.metadata?.render_progress?.total_exports || approvedCount || 0);
  const completedExports = Number(job.metadata?.render_progress?.completed_exports || job.output_video_paths?.length || 0);
  if (job.state === "rendering") {
    return `Rendering ${completedExports}/${totalExports || "?"} approved ${isConsecutiveMode ? "parts" : "exports"}.`;
  }
  if (job.state === "succeeded") {
    return `Rendered ${job.output_video_paths?.length || 0} export${job.output_video_paths?.length === 1 ? "" : "s"}.`;
  }
  if (job.state === "failed") {
    return job.error ? `Render failed: ${job.error}` : "Render failed.";
  }
  if (approvedCount) {
    return `Approved ${approvedCount} ${unitLabel}${approvedCount === 1 ? "" : "s"} for render.`;
  }
  return (job.analysis_notes || []).slice(-1)[0] || "Clip job ready.";
}

function workspaceEyebrowForRoute(kind, feature) {
  if (kind === "generative_home") {
    return "GENERATIVE STUDIO";
  }
  if (kind === "remix") {
    return "CLIP STUDIO";
  }
  if (kind === "series") {
    return "3D SERIES";
  }
  if (kind === "meme") {
    return "MEME STUDIO";
  }
  if (kind === "outputs") {
    return "OUTPUTS LIBRARY";
  }
  if (kind === "publish") {
    return "PUBLISH QUEUE";
  }
  if (kind === "settings") {
    return "SETTINGS";
  }
  return feature === "clip_remix_studio" ? "CLIP STUDIO" : "CONTENT ENGINE";
}

function newItemLabelForRoute(kind) {
  if (kind === "generative_home") {
    return "Back to home";
  }
  if (kind === "series") {
    return "New show";
  }
  if (kind === "meme") {
    return "New meme lab";
  }
  if (kind === "remix") {
    return "New remix session";
  }
  return "Back to home";
}

function deleteLabelForRoute(kind) {
  if (kind === "meme") {
    return "Delete meme lab";
  }
  if (kind === "remix") {
    return "Delete remix session";
  }
  return "Delete show";
}

function clipRemixModeFor(project) {
  const mode = project?.recipe_profile?.model_defaults?.clip_remix_mode;
  if (projectFeatureFor(project) === "clip_remix_studio") {
    return "clip_remix";
  }
  return typeof mode === "string" && mode ? mode : "clip_remix";
}

function matchesRouteProject(project) {
  const route = currentRouteConfig();
  const recipe = recipeForProject(project);
  if (route.kind === "series") {
    return recipe === "series_3d";
  }
  if (route.kind === "meme") {
    return recipe === "meme_video";
  }
  if (route.kind === "remix") {
    return projectFeatureFor(project) === "clip_remix_studio";
  }
  return false;
}

function isUserFacingProject(project) {
  if (state.developerMode) {
    return true;
  }
  return !/\b(smoke|sample|test|fixture|debug|sandbox)\b/i.test(project.name || "");
}

function humanizeIntegrationSource(value) {
  const labels = {
    environment: "the environment",
    codex_auth: "Codex auth",
    workspace_secret: "this workspace",
    none: "no saved source",
  };
  return labels[value] || value || "an unknown source";
}

function humanizeRenderPhase(value) {
  const labels = {
    resolve_identity: "Resolve identity",
    build_shot_timeline: "Build shot timeline",
    build_prompt_packet: "Build prompt packet",
    await_plan_approval: "Waiting for prompt approval",
    generate_preview_audio: "Prepare preview timing",
    generate_preview_stills: "Generate preview stills",
    assemble_paper_cut: "Assemble paper cut",
    await_preview_approval: "Waiting for preview approval",
    generate_motion_shots: "Generate motion shots",
    assemble_final: "Assemble final cut",
    complete: "Complete",
  };
  return labels[value] || value || "Unknown";
}

function nextActionForRenderJob(job) {
  const blockedCount = Object.keys(job?.asset_manifest?.blocked_units || {}).length;
  if (job?.error) {
    return "This render failed. Check the blocked units or provider activity below before trying again.";
  }
  if (blockedCount) {
    if (job?.phase === "await_plan_approval") {
      return "One or more preview stills failed or were rate-limited. Click Retry blocked shots to requeue just those preview stills, or start a fresh render review for a full reset.";
    }
    if (job?.phase === "await_preview_approval") {
      return "One or more motion shots failed. Click Retry blocked shots to requeue only those failed motion shots, or start a fresh render review if you want to restart the whole sequence.";
    }
    return "One or more shot units are blocked. Retry the blocked shots or start a fresh render review.";
  }
  switch (job?.phase) {
    case "await_plan_approval":
      return "Review the prompt packet below. If it looks right, click Start preview to begin the cheap preview pass.";
    case "generate_preview_audio":
    case "generate_preview_stills":
    case "assemble_paper_cut":
    case "generate_motion_shots":
    case "assemble_final":
      return "The engine is working now. This panel checks progress automatically while the render is running.";
    case "await_preview_approval":
      return "Review the preview output. If it looks good, click Render final clip to produce the final version.";
    case "complete":
      return "The render is complete. Open the final output link below.";
    default:
      return "Use Check progress to pull the latest render state.";
  }
}

function taskCardTone(task) {
  if (task?.error || task?.metadata?.error || task?.metadata?.fallback_error) {
    return "is-error";
  }
  if (task?.state === "succeeded") {
    return "is-success";
  }
  return "is-neutral";
}

function renderToastMessage(job) {
  const latestDecision = (job?.decision_log || []).slice(-1)[0];
  if (job?.error) {
    return `Render failed: ${job.error}`;
  }
  if (latestDecision) {
    return `${humanizeRenderPhase(job?.phase)}. ${latestDecision}`;
  }
  return `Checked progress: ${humanizeRenderPhase(job?.phase)}`;
}

function upsertRenderJob(job) {
  if (!job) {
    return;
  }
  const index = state.renderJobs.findIndex((entry) => entry.render_job_id === job.render_job_id);
  if (index >= 0) {
    state.renderJobs[index] = job;
  } else {
    state.renderJobs.unshift(job);
  }
}

function isRunningRenderPhase(phase) {
  return [
    "resolve_identity",
    "build_shot_timeline",
    "build_prompt_packet",
    "generate_preview_audio",
    "generate_preview_stills",
    "assemble_paper_cut",
    "generate_motion_shots",
    "assemble_final",
  ].includes(phase);
}

function shouldAutoRefreshRender(job) {
  return Boolean(job) && !job.error && !Object.keys(job?.asset_manifest?.blocked_units || {}).length && isRunningRenderPhase(job.phase);
}

function nextActorForRenderJob(job) {
  if (!job) {
    return "You";
  }
  if (job.error || Object.keys(job?.asset_manifest?.blocked_units || {}).length) {
    return "You";
  }
  if (job.phase === "await_plan_approval" || job.phase === "await_preview_approval") {
    return "You";
  }
  if (job.phase === "complete") {
    return "Done";
  }
  return "Engine";
}

function renderStateHeadline(job) {
  if (!job) {
    return "Not started";
  }
  if (job.error) {
    return "Needs attention";
  }
  if (Object.keys(job?.asset_manifest?.blocked_units || {}).length) {
    return job.phase === "await_preview_approval" ? "Final blocked" : "Preview blocked";
  }
  if (job.phase === "await_plan_approval") {
    return "Ready for prompt review";
  }
  if (job.phase === "await_preview_approval") {
    return "Preview ready";
  }
  if (job.phase === "complete") {
    return "Final clip ready";
  }
  if (shouldAutoRefreshRender(job)) {
    return "Rendering in progress";
  }
  return "Waiting for update";
}

function renderStatusBadge(job) {
  if (!job) {
    return "Idle";
  }
  if (job.error || Object.keys(job?.asset_manifest?.blocked_units || {}).length) {
    return "Needs attention";
  }
  if (job.phase === "await_plan_approval" || job.phase === "await_preview_approval") {
    return "Waiting for you";
  }
  if (job.phase === "complete") {
    return "Finished";
  }
  if (shouldAutoRefreshRender(job)) {
    return "Running";
  }
  return "Pending";
}

function renderStatusPillClass(job) {
  const badge = renderStatusBadge(job);
  if (badge === "Needs attention") {
    return "danger";
  }
  if (badge === "Waiting for you") {
    return "accent";
  }
  if (badge === "Finished") {
    return "success";
  }
  return "muted";
}

function syncRenderControls(job) {
  const phase = job?.phase;
  const hasJob = Boolean(job);
  const waitingPlan = phase === "await_plan_approval";
  const waitingPreview = phase === "await_preview_approval";
  const running = shouldAutoRefreshRender(job);
  const complete = phase === "complete";
  const blocked = Object.keys(job?.asset_manifest?.blocked_units || {}).length > 0;

  els.approvePlanButton.classList.toggle("hidden", !waitingPlan || blocked);
  els.approvePreviewButton.classList.toggle("hidden", !waitingPreview || blocked);
  els.retryBlockedRenderButton.classList.toggle("hidden", !blocked);
  els.refreshRenderButton.classList.toggle("hidden", !hasJob || waitingPlan || waitingPreview || complete);

  els.approvePlanButton.disabled = !waitingPlan || blocked || renderRefreshInFlight;
  els.approvePreviewButton.disabled = !waitingPreview || blocked || renderRefreshInFlight;
  els.retryBlockedRenderButton.disabled = !blocked || renderRefreshInFlight;
  if (blocked) {
    els.retryBlockedRenderButton.textContent =
      phase === "await_preview_approval" ? "Retry blocked motion shots" : "Retry blocked stills";
  } else {
    els.retryBlockedRenderButton.textContent = "Retry blocked shots";
  }
  els.refreshRenderButton.disabled = !hasJob || renderRefreshInFlight || running;
  els.refreshRenderButton.textContent = running ? "Checking automatically…" : "Check progress";
}

async function refreshRenderJob({ silent = false } = {}) {
  if (!state.latestRenderJob || renderRefreshInFlight) {
    return;
  }

  renderRefreshInFlight = true;
  syncRenderControls(state.latestRenderJob);
  try {
    stopRenderAutoRefresh();
    const previousPhase = state.latestRenderJob.phase;
    state.latestRenderJob = await api(`/api/render-jobs/${state.latestRenderJob.render_job_id}/refresh`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    upsertRenderJob(state.latestRenderJob);
    if (!silent) {
      showToast(renderToastMessage(state.latestRenderJob));
    }
    renderRenderJob();
    if (previousPhase !== "complete" && state.latestRenderJob.phase === "complete" && currentRouteUsesProjects()) {
      showToast("Final clip is ready in Outputs Library.");
      navigateTo("/outputs");
      return;
    }
  } finally {
    renderRefreshInFlight = false;
    syncRenderControls(state.latestRenderJob);
    scheduleRenderAutoRefresh(state.latestRenderJob);
  }
}

function scheduleRenderAutoRefresh(job) {
  stopRenderAutoRefresh();
  if (!shouldAutoRefreshRender(job)) {
    return;
  }
  renderAutoRefreshTimer = window.setTimeout(() => {
    refreshRenderJob({ silent: true }).catch((error) => {
      showToast(error.message, true);
    });
  }, RENDER_AUTO_POLL_MS);
}

function stopRenderAutoRefresh() {
  if (renderAutoRefreshTimer) {
    window.clearTimeout(renderAutoRefreshTimer);
    renderAutoRefreshTimer = null;
  }
}

function shouldAutoRefreshClipJob(job) {
  return Boolean(job && job.state === "rendering" && currentRouteUsesProjects() && state.activeWorkspaceSection === "build");
}

function scheduleClipJobAutoRefresh(job) {
  stopClipJobAutoRefresh();
  if (!shouldAutoRefreshClipJob(job)) {
    return;
  }
  clipJobAutoRefreshTimer = window.setTimeout(() => {
    refreshClipJobStatus({ silent: true }).catch((error) => {
      showToast(error.message, true);
    });
  }, CLIP_JOB_AUTO_POLL_MS);
}

function stopClipJobAutoRefresh() {
  if (clipJobAutoRefreshTimer) {
    window.clearTimeout(clipJobAutoRefreshTimer);
    clipJobAutoRefreshTimer = null;
  }
}

function formatCurrency(value) {
  const number = Number(value || 0);
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 4,
  }).format(number);
}

function toAssetUrl(path) {
  const raw = String(path || "");
  if (!raw) {
    return "#";
  }
  const normalized = raw.replaceAll("\\", "/");
  const cwd = window.location.origin;
  if (normalized.startsWith("/")) {
    const outputMarker = "/output/";
    const dataMarker = "/data/";
    if (normalized.includes(outputMarker)) {
      return `${cwd}/media/output/${normalized.split(outputMarker)[1]}`;
    }
    if (normalized.includes(dataMarker)) {
      return `${cwd}/media/data/${normalized.split(dataMarker)[1]}`;
    }
  }
  if (normalized.startsWith("output/")) {
    return `${cwd}/media/output/${normalized.slice("output/".length)}`;
  }
  if (normalized.startsWith("data/")) {
    return `${cwd}/media/data/${normalized.slice("data/".length)}`;
  }
  return normalized;
}

let toastTimer = null;
function showToast(message, isError = false) {
  els.toast.textContent = message;
  els.toast.hidden = false;
  els.toast.style.background = isError ? "rgba(131, 33, 33, 0.94)" : "rgba(24, 20, 15, 0.92)";
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => {
    els.toast.hidden = true;
  }, 3200);
}
