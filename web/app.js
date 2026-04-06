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
  characterAssets: [],
  latestRenderJob: null,
  clipJobRenderInFlightId: null,
  clipJobAnalyzePending: null,
  characterGenerationPending: false,
  sourceCreatePending: null,
  publishSelectedOutputIds: [],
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
    "chooserCustomCard",
    "chooserAutoAiCard",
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
    "sourceFormStatus",
    "sourceList",
    "sourceCount",
    "sourceLibrarySection",
    "characterStudioSection",
    "characterAssetCount",
    "characterGenerationNote",
    "generateCharactersForm",
    "generateCharactersButton",
    "characterAssetList",
    "inputsRegenerateTitle",
    "inputsRegenerateNote",
    "inputsRegenerateButton",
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
    "publishOutputChecklist",
    "selectAllPublishOutputsButton",
    "clearPublishOutputsButton",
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
  els.chooserCustomCard.addEventListener("click", () => navigateTo("/generative/custom"));
  els.chooserAutoAiCard.addEventListener("click", () => navigateTo("/generative/auto-ai"));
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
  els.generateCharactersForm.addEventListener("submit", onGenerateCharacters);
  els.createSourceForm.addEventListener("submit", onCreateSource);
  els.assetList.addEventListener("click", onAssetListClick);
  els.sourceList.addEventListener("click", onSourceListClick);
  els.inputsRegenerateButton.addEventListener("click", onRegenerateFromInputs);
  els.generateIdeasForm.addEventListener("submit", onGenerateIdeas);
  els.createEpisodeForm.addEventListener("submit", onCreateEpisode);
  els.analyzeClipJobForm.addEventListener("submit", onAnalyzeClipSource);
  els.renderEpisodeForm.addEventListener("submit", onPrepareRenderPlan);
  els.approvePlanButton.addEventListener("click", onApproveRenderPlan);
  els.retryBlockedRenderButton.addEventListener("click", onRetryBlockedRender);
  els.refreshRenderButton.addEventListener("click", onRefreshRender);
  els.approvePreviewButton.addEventListener("click", onApprovePreview);
  els.publishEpisodeForm.addEventListener("submit", onPublishEpisode);
  els.publishEpisodeForm.output_id?.addEventListener("change", onPrimaryPublishOutputChange);
  els.publishOutputChecklist.addEventListener("change", onPublishOutputChecklistChange);
  els.selectAllPublishOutputsButton.addEventListener("click", onSelectAllPublishOutputs);
  els.clearPublishOutputsButton.addEventListener("click", onClearPublishOutputs);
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
    "/generative/custom": { kind: "custom", title: "Custom Mode", feature: "generative_studio", recipe: "custom_mode" },
    "/generative/auto-ai": { kind: "auto_ai", title: "Auto AI Mode", feature: "generative_studio", recipe: "auto_ai_mode" },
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
  return ["series", "meme", "custom", "auto_ai", "remix"].includes(currentRouteConfig().kind);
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
  state.characterAssets = [];
  state.latestRenderJob = null;
  state.clipJobRenderInFlightId = null;
  state.clipJobAnalyzePending = null;
  state.characterGenerationPending = false;
  state.sourceCreatePending = null;
  state.publishSelectedOutputIds = [];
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
    if (els.sourceFormStatus) {
      els.sourceFormStatus.textContent = "";
      els.sourceFormStatus.classList.add("hidden");
    }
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
    state.characterAssets = (assetsPayload.character_assets || []).filter(isGeneratedCharacterAsset);
    state.sources = sourcesPayload.sources || [];
    state.clipJobs = clipJobsPayload.clip_jobs || [];
    state.renderJobs = renderJobsPayload.render_jobs || [];
    state.publishJobs = publishJobsPayload.publish_jobs || [];
    state.clipJobAnalyzePending = null;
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
    custom: "Custom projects",
    auto_ai: "Auto AI labs",
    remix: "Clip remix sessions",
  };
  const emptyMessages = {
    series: "No shows yet. Create one from the brief.",
    meme: "No meme labs yet. Create one from the brief.",
    custom: "No custom projects yet. Start from a custom brief.",
    auto_ai: "No Auto AI labs yet. Create one to research trends and draft shorts automatically.",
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
  renderCharacterAssets();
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
  if (els.characterAssetList) {
    els.characterAssetList.innerHTML = "No characters generated yet.";
  }
  if (els.characterAssetCount) {
    els.characterAssetCount.textContent = "0";
  }
  els.sourceList.innerHTML = "No sources attached yet.";
  if (els.sourceFormStatus) {
    els.sourceFormStatus.textContent = "";
    els.sourceFormStatus.classList.add("hidden");
  }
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
  const characterGateActive = generative && shouldGatePlotOnCharacters();
  const meme = recipe === "meme_video";
  const custom = recipe === "custom_mode";
  const autoAi = recipe === "auto_ai_mode";
  const clipRemix = route.kind === "remix";
  const generateIdeasButton = els.generateIdeasForm?.querySelector('button[type="submit"]');

  els.openOverviewSection.textContent = generative ? "Brief" : "Overview";
  els.openInputsSection.textContent = generative ? "Characters" : "Inputs";
  els.openBuildSection.textContent = generative ? "Plot" : "Build";
  els.openBuildSection.disabled = characterGateActive;
  els.openBuildSection.title = characterGateActive
    ? "Generate the character set first to unlock plot."
    : "";

  els.createSourceForm.classList.toggle("hidden", generative);
  els.sourceLibrarySection.classList.toggle("hidden", generative);

  els.inputsEyebrow.textContent = generative ? "CHARACTER GENERATION" : "SOURCE INPUTS";
  els.inputsTitle.textContent = generative ? "Generate the constant cast first" : "Source material for remixing";
  els.inputsNote.textContent = generative
    ? "Start with what you want to make, then lock the named character set here. The cast stays constant later when you generate plot ideas, drafts, and renders."
    : "Bring in uploaded footage or a YouTube source, then approve the cuts you want to turn into short-form outputs.";
  if (els.inputsRegenerateTitle) {
    els.inputsRegenerateTitle.textContent = generative
      ? characterGateActive
        ? "Character generation comes first"
        : "Move from cast to plot"
      : "Re-run clip build from current inputs";
  }
  if (els.inputsRegenerateNote) {
    els.inputsRegenerateNote.textContent = generative
      ? characterGateActive
        ? "This step stays locked until you generate the constant cast. Once the characters are visible here, plot generation unlocks."
        : "With the cast locked, generate fresh plot ideas from the current brief, assets, and named characters."
      : "After changing sources, re-run clip analysis so the next candidates use the current source list and build settings.";
  }
  if (els.inputsRegenerateButton) {
    els.inputsRegenerateButton.textContent = generative
      ? characterGateActive
        ? "Generate characters first"
        : "Generate plot ideas from this cast"
      : "Re-run clip analysis";
    els.inputsRegenerateButton.disabled = characterGateActive;
  }

  if (meme) {
    els.generativeEyebrow.textContent = "CAST-LED CONCEPTS AND DRAFTS";
    els.generativeTitle.textContent = "Generate meme concepts from the locked cast";
    els.generativeNote.textContent = characterGateActive
      ? "Generate the constant cast first. Once the characters are locked, the app can build meme concepts and drafts around them."
      : "Now that the cast is locked, generate concept batches, choose the best format, and create meme drafts that keep those characters consistent.";
    els.ideaSectionLabel.textContent = "Concept batches";
    els.episodeSectionLabel.textContent = "Drafts";
    els.createEpisodeLabel.textContent = "Selected concept batch";
    els.createEpisodeButton.textContent = "Create draft";
    if (generateIdeasButton) {
      generateIdeasButton.textContent = "Generate concept batch";
      generateIdeasButton.disabled = characterGateActive;
    }
    els.renderEyebrow.textContent = "PROMPT REVIEW AND MEME RENDER";
    els.renderTitle.textContent = "Review prompts before export";
    els.renderNote.textContent =
      "Meme drafts still use prompt review before the app spends on renders, but the prompts stay tighter and format-led.";
  } else if (custom) {
    els.generativeEyebrow.textContent = "CAST-LED IDEAS AND DRAFTS";
    els.generativeTitle.textContent = "Turn the locked cast into custom plot ideas";
    els.generativeNote.textContent = characterGateActive
      ? "Generate the constant cast first. The custom plot lane unlocks after the named characters are ready."
      : "With the character set locked, turn the brief into original short-form ideas and draft the strongest direction.";
    els.ideaSectionLabel.textContent = "Plot ideas";
    els.episodeSectionLabel.textContent = "Custom drafts";
    els.createEpisodeLabel.textContent = "Selected plot idea";
    els.createEpisodeButton.textContent = "Create custom draft";
    if (generateIdeasButton) {
      generateIdeasButton.textContent = "Generate plot ideas";
      generateIdeasButton.disabled = characterGateActive;
    }
    els.renderEyebrow.textContent = "PROMPT REVIEW AND CUSTOM RENDER";
    els.renderTitle.textContent = "Review prompts before export";
    els.renderNote.textContent = "Custom mode still uses prompt review, but the prompts adapt to your brief instead of forcing a canned format.";
  } else if (autoAi) {
    els.generativeEyebrow.textContent = "TREND SCAN, PLOT IDEAS, AND DRAFTS";
    els.generativeTitle.textContent = "Research trends, then write plot ideas for the locked cast";
    els.generativeNote.textContent =
      characterGateActive
        ? "Generate the constant cast first. Then Auto AI Mode can scan live signals and turn them into ideas built for that same recurring cast."
        : "Each idea refresh uses a SearXNG-backed trend scan across the web, Reddit, news, and creator surfaces before drafting new short-form plot ideas for the locked cast.";
    els.ideaSectionLabel.textContent = "Trend-backed plot ideas";
    els.episodeSectionLabel.textContent = "Auto AI drafts";
    els.createEpisodeLabel.textContent = "Selected trend plot";
    els.createEpisodeButton.textContent = "Create auto draft";
    if (generateIdeasButton) {
      generateIdeasButton.textContent = "Research and generate plot ideas";
      generateIdeasButton.disabled = characterGateActive;
    }
    els.renderEyebrow.textContent = "PROMPT REVIEW AND AUTO AI RENDER";
    els.renderTitle.textContent = "Review prompts before export";
    els.renderNote.textContent =
      "Auto AI mode researches live web signals through SearXNG first, then turns them into short-form drafts that still pass through prompt review before spend.";
  } else {
    els.generativeEyebrow.textContent = "PLOT IDEAS AND EPISODE DRAFTS";
    els.generativeTitle.textContent = "Generate plot ideas from the locked cast";
    els.generativeNote.textContent = characterGateActive
      ? "Generate the constant cast first. The plot lane unlocks once the named characters are visible in the Characters step."
      : "With the cast locked, generate plot ideas, choose the strongest one, and turn it into an episode draft.";
    els.ideaSectionLabel.textContent = "Plot ideas";
    els.episodeSectionLabel.textContent = "Episodes";
    els.createEpisodeLabel.textContent = "Selected plot idea";
    els.createEpisodeButton.textContent = "Create episode draft";
    if (generateIdeasButton) {
      generateIdeasButton.textContent = "Generate plot ideas";
      generateIdeasButton.disabled = characterGateActive;
    }
    els.renderEyebrow.textContent = "PROMPT REVIEW AND RENDER";
    els.renderTitle.textContent = "Review prompts before spend";
    els.renderNote.textContent = "The prompt packet is the decision point before real generation spend starts.";
  }
  if (generative && els.createEpisodeButton) {
    els.createEpisodeButton.disabled = characterGateActive || !state.ideas.length;
  }
  els.remixEyebrow.textContent = clipRemix ? "CLIP REMIX" : "CLIP REMIX";
  els.remixTitle.textContent = "Analyze long-form source, pick the strongest cuts, export shorts";
  els.remixNote.textContent =
    "Bring in a long video or YouTube link, let the engine find viral-ready moments, then approve and export the strongest cuts.";
  if (els.refineBriefLabel) {
    els.refineBriefLabel.textContent = clipRemix
      ? "Refine remix guidance"
      : meme
        ? "Refine meme brief"
        : custom
          ? "Refine custom brief"
          : autoAi
            ? "Refine auto AI brief"
        : "Refine show brief";
  }
  if (els.refineBriefSubmitButton) {
    els.refineBriefSubmitButton.textContent = clipRemix
      ? "Update remix guidance"
      : meme
        ? "Update meme brief"
        : custom
          ? "Update custom brief"
          : autoAi
            ? "Update auto AI brief"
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
  const showCreation = !hasProject && ["series", "meme", "custom", "auto_ai"].includes(route.kind);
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
  if (section === "build" && shouldGatePlotOnCharacters()) {
    state.activeWorkspaceSection = "inputs";
    syncWorkspaceSectionVisibility();
    showToast("Generate the constant cast first. Plot generation unlocks after the character set is ready.", true);
    return;
  }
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
  const trendResearch = recipe.model_defaults?.trend_research || null;
  const route = currentRouteConfig();
  const summaryLabels = {
    series: { eyebrow: "SELECTED SHOW", title: "Show brief and setup" },
    meme: { eyebrow: "SELECTED MEME LAB", title: "Meme lab brief and setup" },
    custom: { eyebrow: "SELECTED CUSTOM MODE", title: "Custom brief and setup" },
    auto_ai: { eyebrow: "SELECTED AUTO AI LAB", title: "Trend scan and setup" },
    remix: { eyebrow: "CLIP REMIX SESSION", title: "Session brief and source strategy" },
  };
  const labels = summaryLabels[route.kind] || { eyebrow: "SELECTED ITEM", title: "Workspace summary" };
  els.overviewEyebrow.textContent = labels.eyebrow;
  els.overviewTitle.textContent = labels.title;
  els.projectOutputsEyebrow.textContent =
    route.kind === "series"
      ? "SHOW OUTPUTS"
      : route.kind === "meme"
        ? "MEME OUTPUTS"
        : route.kind === "custom"
          ? "CUSTOM OUTPUTS"
          : route.kind === "auto_ai"
            ? "AUTO AI OUTPUTS"
            : "REMIX OUTPUTS";
  els.projectOutputsTitle.textContent =
    route.kind === "series"
      ? "Finished clips inside this show"
      : route.kind === "meme"
        ? "Draft exports inside this meme lab"
        : route.kind === "custom"
          ? "Finished clips inside this custom project"
          : route.kind === "auto_ai"
            ? "Finished clips inside this Auto AI lab"
        : "Finished shorts inside this remix session";
  els.projectSummary.innerHTML = `
    <div class="meta-grid">
      <div class="meta-item"><span>${route.kind === "series" ? "Studio" : "Feature"}</span><strong>${escapeHtml(humanizeProjectFeature(feature))}</strong></div>
      <div class="meta-item"><span>${route.kind === "series" ? "Pipeline" : "Recipe"}</span><strong>${escapeHtml(humanizeRecipeFamily(recipeForProject(project)))}</strong></div>
      <div class="meta-item"><span>${route.kind === "remix" ? "Target platforms" : "Platforms"}</span><strong>${escapeHtml((project.platform_targets || []).join(", "))}</strong></div>
      <div class="meta-item"><span>Attachments</span><strong>${attachmentCount}</strong></div>
    </div>
    <div class="data-card">
      <strong>${
        route.kind === "remix"
          ? "Remix brief"
          : route.kind === "meme"
            ? "Meme brief"
            : route.kind === "custom"
              ? "Custom brief"
              : route.kind === "auto_ai"
                ? "Auto AI brief"
                : "Show brief"
      }</strong>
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
    ${
      route.kind === "auto_ai" && trendResearch
        ? `<div class="data-card">
            <strong>Trend scan</strong>
            <p>${escapeHtml(trendResearch.summary || "Trend scan has not produced a usable summary yet.")}</p>
            <div class="tag-row">
              ${trendResearch.provider ? `<span class="pill muted">${escapeHtml(String(trendResearch.provider).replaceAll("_", " "))}</span>` : ""}
              <span class="pill muted">${escapeHtml((trendResearch.status || "unknown").replaceAll("_", " "))}</span>
              <span class="pill muted">${escapeHtml(String(trendResearch.signal_count || 0))} signals</span>
              ${Array.isArray(trendResearch.queries) ? trendResearch.queries.slice(0, 3).map((query) => `<span class="pill muted">${escapeHtml(query)}</span>`).join("") : ""}
            </div>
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
          subtitle: output.caption_preview || output.source_title || job.clip_job_id,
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
  const hasStoryArtifacts = Boolean(state.ideas.length || state.episodes.length || state.renderJobs.length);
  if (hasOutputs) {
    return "overview";
  }
  if (feature === "clip_remix_studio") {
    return state.sources.length ? "build" : "inputs";
  }
  if (!state.characterAssets.length && !hasStoryArtifacts) {
    return "inputs";
  }
  return "build";
}

function hasGeneratedCharacterSet() {
  return state.characterAssets.length > 0;
}

function shouldGatePlotOnCharacters() {
  return currentFeatureContext() === "generative_studio"
    && !hasGeneratedCharacterSet()
    && !state.ideas.length
    && !state.episodes.length
    && !state.renderJobs.length;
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
            <div class="row-actions card-actions">
              <button class="ghost-button compact-button" type="button" data-action="edit-asset" data-asset-id="${escapeHtml(
                asset.asset_id
              )}">Edit label</button>
              <button class="ghost-button compact-button danger-button" type="button" data-action="delete-asset" data-asset-id="${escapeHtml(
                asset.asset_id
              )}">Remove</button>
            </div>
          </div>
        `
      )
      .join("");
  }

  populateSelect(els.createSourceForm.asset_id, state.assets, "asset_id", "label", "Choose an uploaded asset");
}

function renderCharacterAssets() {
  if (!els.characterStudioSection || !els.characterAssetList || !els.characterAssetCount) {
    return;
  }
  const generative = currentFeatureContext() === "generative_studio";
  els.characterStudioSection.classList.toggle("hidden", !generative);
  if (!generative) {
    return;
  }

  els.characterAssetCount.textContent = String(state.characterAssets.length);
  if (els.generateCharactersButton) {
    els.generateCharactersButton.textContent = state.characterAssets.length ? "Regenerate characters" : "Generate characters";
    els.generateCharactersButton.disabled = state.characterGenerationPending;
  }
  const renderModel =
    state.characterAssets[0]?.metadata?.generator_model ||
    state.selectedProject?.provider_preferences?.image_model_name ||
    "google/nano-banana-2";
  if (els.characterGenerationNote) {
    els.characterGenerationNote.textContent = state.characterAssets.length
      ? `These characters are the constant cast for this project. They were generated before plot so later ideas and drafts can stay visually and socially consistent. Current image lane: ${renderModel}.`
      : `Generate a constant cast from the brief before you move on to plot and drafts. Character stills use ${renderModel}.`;
  }

  if (state.characterGenerationPending) {
    els.characterAssetList.innerHTML = `
      <div class="data-card pending-card">
        <div class="item-title">
          <strong>Generating character set…</strong>
          <span class="pill accent">working</span>
        </div>
        <p class="media-subtitle">Writing the cast from your brief, then rendering each character with Nano Banana.</p>
      </div>
    `;
    return;
  }

  if (!state.characterAssets.length) {
    els.characterAssetList.innerHTML = `<div class="empty-state">No characters generated yet.</div>`;
    return;
  }

  els.characterAssetList.innerHTML = state.characterAssets
    .map((asset) => {
      const previewPath = asset.metadata?.generated_image_path || asset.reference_paths?.[0] || "";
      const generatorModel = asset.metadata?.generator_model || asset.metadata?.generator || "nano banana";
      return `
        <article class="character-card">
          ${
            previewPath
              ? `<img class="character-preview" src="${toAssetUrl(previewPath)}" alt="${escapeHtml(asset.name)}" />`
              : `<div class="character-preview placeholder">No preview</div>`
          }
          <div class="character-copy">
            <div class="item-title">
              <strong>${escapeHtml(asset.name)}</strong>
              <span class="pill muted">${escapeHtml(asset.archetype || "cast")}</span>
            </div>
            <p class="media-subtitle">${escapeHtml(asset.social_role || "")}</p>
            <div class="tag-row">
              <span class="pill muted">${escapeHtml(generatorModel)}</span>
              <span class="pill muted">${escapeHtml(asset.metadata?.character_id || asset.character_asset_id)}</span>
            </div>
          </div>
        </article>
      `;
    })
    .join("");
}

function renderSources() {
  els.sourceCount.textContent = String(state.sources.length);
  const sourceMarkup = state.sources.length
    ? state.sources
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
            <div class="row-actions card-actions">
              <button class="ghost-button compact-button" type="button" data-action="edit-source" data-source-id="${escapeHtml(
                source.source_id
              )}">Edit</button>
              <button class="ghost-button compact-button danger-button" type="button" data-action="delete-source" data-source-id="${escapeHtml(
                source.source_id
              )}">Remove</button>
            </div>
          </div>
        `
      )
      .join("")
    : `<div class="empty-state">No sources attached yet.</div>`;
  const pendingMarkup = state.sourceCreatePending
    ? `
      <div class="data-card pending-card">
        <div class="item-title">
          <strong>${escapeHtml(state.sourceCreatePending.title || "Adding source")}</strong>
          <span class="pill accent">working</span>
        </div>
        <p class="media-subtitle">${escapeHtml(state.sourceCreatePending.message)}</p>
      </div>
    `
    : "";
  els.sourceList.innerHTML = pendingMarkup + sourceMarkup;

  populateSelect(els.analyzeClipJobForm.source_id, state.sources, "source_id", "title", "Choose a source");
  const sourceSelect = els.analyzeClipJobForm?.source_id;
  if (sourceSelect && !sourceSelect.value && state.sources.length === 1) {
    sourceSelect.value = state.sources[0].source_id;
  }
}

function renderIdeas() {
  els.ideaCount.textContent = String(state.ideas.length);
  if (!state.ideas.length) {
    els.ideaList.innerHTML = `<div class="empty-state">${
      shouldGatePlotOnCharacters()
        ? "Generate the constant cast in Characters first. Plot ideas unlock right after that."
        : "No ideas yet."
    }</div>`;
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
  els.clipJobCount.textContent = String(state.clipJobs.length + (state.clipJobAnalyzePending ? 1 : 0));
  const pendingCard = state.clipJobAnalyzePending
    ? `
      <div class="job-card is-active">
        <div class="item-title">
          <strong>Analyzing source...</strong>
          <span class="pill muted">analyzing</span>
        </div>
        <div>${escapeHtml(state.clipJobAnalyzePending.sourceTitle || "Preparing source analysis")}</div>
        <div class="tag-row">
          <span class="pill muted">${escapeHtml(humanizeClipAnalysisMode(state.clipJobAnalyzePending.analysisMode || "viral_intelligence"))}</span>
          <span class="pill muted">${escapeHtml(state.clipJobAnalyzePending.subtitlePreset || "clean")} captions</span>
        </div>
      </div>
    `
    : "";
  if (!state.clipJobs.length) {
    if (state.clipJobAnalyzePending) {
      const pending = state.clipJobAnalyzePending;
      els.clipJobList.innerHTML = pendingCard;
      els.clipJobDetails.innerHTML = `
        <div class="block-head">
          <span>Clip job review</span>
          <span class="pill accent">analyzing</span>
        </div>
        <div class="data-card">
          <strong>What is happening now</strong>
          <p>Analyzing the source and building candidate clips now.</p>
          <p>The engine is checking transcript cues, picking the best windows, and preparing the review cards for you.</p>
          <p>Mode: ${escapeHtml(humanizeClipAnalysisMode(pending.analysisMode || "viral_intelligence"))}.</p>
        </div>
      `;
    } else {
      els.clipJobList.innerHTML = `<div class="empty-state">No clip analysis jobs yet.</div>`;
      els.clipJobDetails.innerHTML = "Select a clip job to approve candidates and render exports.";
    }
    return;
  }

  els.clipJobList.innerHTML = pendingCard + state.clipJobs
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
  const friendlyError = job.error ? friendlyClipJobError(job) : "";
  const technicalError = clipJobTechnicalError(job);
  const progressSummary =
    job.state === "rendering"
      ? `Rendering ${completedExports}/${totalExports || "?"} approved exports${currentCandidate ? ` · working on ${decodeHtmlEntities(currentCandidate.title)}` : ""}`
      : job.state === "succeeded"
        ? `Rendered ${job.output_video_paths?.length || 0} exports.`
        : job.state === "failed"
          ? `Render failed · ${friendlyError || "The short could not be exported."}`
          : `Approved ${job.approved_candidate_ids?.length || 0} candidate${job.approved_candidate_ids?.length === 1 ? "" : "s"}.`;
  const isConsecutiveMode = job.metadata?.analysis_config?.analysis_mode === "consecutive_parts";
  const analysisMode = job.metadata?.analysis_config?.analysis_mode || "viral_intelligence";
  const editorialSelection = job.metadata?.editorial_selection || {};
  const blockedReason = editorialSelection.blocked_reason || "";
  const selectionProvider = editorialSelection.selection_provider || "";
  const selectionSummary =
    analysisMode === "viral_intelligence"
      ? blockedReason === "missing_transcript"
        ? "AI selection blocked because transcript/captions were unavailable."
        : editorialSelection.ai_ranked
          ? `AI-ranked candidate selection ran successfully${selectionProvider ? ` via ${selectionProvider}` : ""}.`
          : "AI ranking was not used; heuristic fallback ordering is shown."
      : editorialSelection.subtitle_available === false
        ? "Sequential parts were built without transcript timing, so subtitles will not be burned into the exports."
        : "Sequential parts were built with transcript timing and subtitle support.";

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
      <p>${escapeHtml(selectionSummary)}</p>
      ${
        job.state === "rendering"
          ? `<p>This panel refreshes automatically while export rendering is in progress.</p>`
          : ""
      }
      ${job.error ? `<p>${escapeHtml(friendlyError)}</p>` : ""}
    </div>
    <div class="candidate-actions">
      <button id="approveClipCandidatesButton" class="secondary-button" type="button" ${job.state === "rendering" ? "disabled" : ""}>${isConsecutiveMode ? "Approve selected parts" : "Approve selected candidates"}</button>
      <button id="renderClipCandidatesButton" class="primary-button" type="button" ${(job.state === "rendering" || !(job.approved_candidate_ids || []).length) ? "disabled" : ""}>
        ${job.state === "rendering" ? "Rendering shorts..." : isConsecutiveMode ? "Render approved parts" : "Render approved shorts"}
      </button>
      <button id="refreshClipJobButton" class="ghost-button" type="button">Refresh status</button>
    </div>
    <div class="stack-list">${candidateCards || `<p class="empty-state">${analysisMode === "viral_intelligence" && blockedReason === "missing_transcript" ? "No candidates were generated because viral intelligence needs usable transcript cues. Try a source with captions/subtitles or switch to Consecutive parts." : "No candidates generated yet."}</p>`}</div>
    ${outputs ? `<details><summary>Rendered outputs</summary><ul>${outputs}</ul></details>` : ""}
    ${technicalError ? `<details><summary>Technical error details</summary><pre>${escapeHtml(technicalError)}</pre></details>` : ""}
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
  const selectedSet = new Set(
    (state.publishSelectedOutputIds || []).filter((id) => outputs.some((output) => output.id === id))
  );
  populateSelect(form.output_id, outputs, "id", "label", "Choose a finished clip");
  if (currentValue && outputs.some((output) => output.id === currentValue)) {
    form.output_id.value = currentValue;
  } else if (outputs.length === 1) {
    form.output_id.value = outputs[0].id;
  } else if (!form.output_id.value && outputs.length) {
    form.output_id.value = outputs[0].id;
  }
  if (!selectedSet.size && form.output_id?.value) {
    selectedSet.add(form.output_id.value);
  }
  state.publishSelectedOutputIds = Array.from(selectedSet);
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
  renderPublishOutputChecklist(outputs);
  populateTikTokAccountSelect();
}

function renderPublishOutputChecklist(outputs) {
  if (!els.publishOutputChecklist) {
    return;
  }
  const selectedSet = new Set(state.publishSelectedOutputIds || []);
  if (!outputs.length) {
    els.publishOutputChecklist.innerHTML = `<div class="empty-state">No finished clips available yet.</div>`;
    return;
  }
  els.publishOutputChecklist.innerHTML = outputs
    .map(
      (output) => `
        <label class="publish-output-option ${selectedSet.has(output.id) ? "is-selected" : ""}">
          <input type="checkbox" data-publish-output-id="${escapeHtml(output.id)}" ${selectedSet.has(output.id) ? "checked" : ""} />
          <span class="publish-output-copy">
            <span class="publish-output-title">
              <strong>${escapeHtml(output.title || "Finished clip")}</strong>
              <span class="pill muted">${escapeHtml(output.kind || "clip")}</span>
            </span>
            <span class="media-subtitle">${escapeHtml(output.subtitle || output.path || output.id)}</span>
          </span>
        </label>
      `
    )
    .join("");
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
      initial_idea_count: 0,
    };
    const endpoint =
      route.kind === "series"
        ? "/api/shows/from-brief"
        : route.kind === "meme"
          ? "/api/meme-labs/from-brief"
          : route.kind === "custom"
            ? "/api/custom-studios/from-brief"
            : route.kind === "auto_ai"
              ? "/api/auto-ai-labs/from-brief"
              : "/api/shows/from-brief";
    const result = await api(endpoint, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    state.selectedProjectId = result.project.project_id;
    event.currentTarget.reset();
    syncStudioMode();
    const createdLabel =
      route.kind === "meme"
        ? "meme lab"
        : route.kind === "custom"
          ? "custom project"
          : route.kind === "auto_ai"
            ? "Auto AI lab"
            : "show";
    showToast(`Created ${createdLabel}: ${result.project.name}. Generate the constant cast next.`);
    await loadProjects();
    setWorkspaceSection("inputs");
    syncProjectCreationVisibility();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onCreateDirectCutSession(event) {
  event.preventDefault();
  const formElement = event.currentTarget;
  const form = new FormData(formElement);
  const fileInput = formElement.querySelector('input[name="file"]');
  const files = Array.from(fileInput?.files || []).filter((file) => file.size > 0);
  const hasFiles = files.length > 0;
  const hasYoutube = Boolean(String(form.get("youtube_url") || "").trim());
  if (!hasFiles && !hasYoutube) {
    showToast("Add a source file or YouTube URL first.", true);
    return;
  }
  if (hasFiles && hasYoutube) {
    showToast("Use either one YouTube URL or uploaded video files, not both in the same submission.", true);
    return;
  }
  try {
    state.latestRenderJob = null;
    let firstSessionId = null;
    if (hasYoutube) {
      form.delete("file");
      const result = await api("/api/remix/sessions", {
        method: "POST",
        body: form,
      });
      firstSessionId = result.session.project_id;
    } else {
      const baseTitle = String(form.get("title") || "").trim();
      for (const [index, file] of files.entries()) {
        const requestForm = new FormData();
        requestForm.set(
          "title",
          baseTitle
            ? files.length === 1
              ? baseTitle
              : `${baseTitle} ${index + 1}`
            : file.name.replace(/\.[^.]+$/, "")
        );
        requestForm.set("file", file);
        requestForm.set("rights_confirmed", form.get("rights_confirmed") === "on" ? "true" : "false");
        requestForm.set("preferred_clip_count", String(form.get("preferred_clip_count") || "6"));
        requestForm.set("analysis_mode", String(form.get("analysis_mode") || "viral_intelligence"));
        requestForm.set("framing_mode", String(form.get("framing_mode") || "auto"));
        requestForm.set("subtitle_preset", String(form.get("subtitle_preset") || "clean"));
        requestForm.set("min_clip_seconds", String(form.get("min_clip_seconds") || "10"));
        requestForm.set("max_clip_seconds", String(form.get("max_clip_seconds") || "24"));
        const result = await api("/api/remix/sessions", {
          method: "POST",
          body: requestForm,
        });
        if (!firstSessionId) {
          firstSessionId = result.session.project_id;
        }
      }
    }
    if (firstSessionId) {
      state.selectedProjectId = firstSessionId;
    }
    formElement.reset();
    showToast(
      hasFiles && files.length > 1
        ? `Created ${files.length} source sessions. Review the first one now.`
        : "Source session created. Review candidate clips next."
    );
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
        : route.kind === "custom"
          ? "Custom brief updated."
          : route.kind === "auto_ai"
            ? "Auto AI brief and trend focus updated."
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
  const fileInput = formElement.querySelector('input[name="file"]');
  const files = Array.from(fileInput?.files || []).filter((file) => file.size > 0);
  const labelValue = String(new FormData(formElement).get("label") || "").trim();
  if (!files.length) {
    showToast("Choose one or more files first.", true);
    return;
  }
  try {
    for (const [index, file] of files.entries()) {
      const form = new FormData();
      form.set("file", file);
      const computedLabel =
        files.length === 1
          ? labelValue
          : labelValue
            ? `${labelValue} ${index + 1}`
            : "";
      if (computedLabel) {
        form.set("label", computedLabel);
      }
      await api(`/api/projects/${state.selectedProjectId}/assets/upload`, {
        method: "POST",
        body: form,
      });
    }
    formElement.reset();
    showToast(files.length === 1 ? "Asset uploaded." : `Uploaded ${files.length} assets.`);
    await reloadSelectedProject();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onGenerateCharacters(event) {
  event.preventDefault();
  if (!state.selectedProjectId) {
    showToast("Select a generative project first.", true);
    return;
  }
  const form = new FormData(event.currentTarget);
  const submitButton = els.generateCharactersButton;
  try {
    state.characterGenerationPending = true;
    if (submitButton) {
      submitButton.disabled = true;
      submitButton.textContent = "Generating characters...";
    }
    renderCharacterAssets();
    await new Promise((resolve) => window.requestAnimationFrame(() => window.setTimeout(resolve, 0)));
    const result = await api(`/api/projects/${state.selectedProjectId}/characters/generate`, {
      method: "POST",
      body: JSON.stringify({
        count: Number(form.get("count") || 4),
        style_note: String(form.get("style_note") || "").trim() || null,
      }),
    });
    state.characterGenerationPending = false;
    showToast(
      `Generated ${result.character_assets?.length || 0} constant characters with ${result.image_model || "Nano Banana"}.`
    );
    await reloadSelectedProject();
    setWorkspaceSection("inputs");
  } catch (error) {
    state.characterGenerationPending = false;
    renderCharacterAssets();
    showToast(error.message, true);
  } finally {
    if (submitButton) {
      submitButton.disabled = false;
    }
    renderCharacterAssets();
  }
}

async function onCreateSource(event) {
  event.preventDefault();
  if (!state.selectedProjectId) {
    showToast("Select a clip remix session first.", true);
    return;
  }
  const formElement = event.currentTarget;
  const form = new FormData(formElement);
  const submitButton = formElement.querySelector('button[type="submit"]');
  const previousButtonLabel = submitButton?.textContent || "Add source";
  const title = String(form.get("title") || "").trim();
  const youtubeUrl = String(form.get("youtube_url") || "").trim();
  const assetId = String(form.get("asset_id") || "").trim();
  try {
    const pendingTitle = title || (youtubeUrl ? "YouTube source" : "Uploaded source");
    const pendingMessage = youtubeUrl
      ? "Adding the YouTube source, downloading it, and extracting transcript cues. This can take a bit."
      : assetId
        ? "Linking the uploaded asset as a remix source."
        : "Adding source.";
    state.sourceCreatePending = {
      title: pendingTitle,
      message: pendingMessage,
    };
    if (els.sourceFormStatus) {
      els.sourceFormStatus.textContent = pendingMessage;
      els.sourceFormStatus.classList.remove("hidden");
    }
    if (submitButton) {
      submitButton.disabled = true;
      submitButton.textContent = youtubeUrl ? "Adding source..." : "Saving source...";
    }
    renderSources();
    await api(`/api/projects/${state.selectedProjectId}/sources`, {
      method: "POST",
      body: JSON.stringify({
        title: form.get("title"),
        rights_confirmed: Boolean(form.get("rights_confirmed")),
        asset_id: assetId || null,
        youtube_url: youtubeUrl || null,
      }),
    });
    formElement.reset();
    state.sourceCreatePending = null;
    if (els.sourceFormStatus) {
      els.sourceFormStatus.textContent = "Source added. It is now available in the source list below.";
      els.sourceFormStatus.classList.remove("hidden");
    }
    showToast("Source added.");
    await reloadSelectedProject();
    setWorkspaceSection("inputs");
  } catch (error) {
    state.sourceCreatePending = null;
    if (els.sourceFormStatus) {
      els.sourceFormStatus.textContent = error.message;
      els.sourceFormStatus.classList.remove("hidden");
    }
    renderSources();
    showToast(error.message, true);
  } finally {
    if (submitButton) {
      submitButton.disabled = false;
      submitButton.textContent = previousButtonLabel;
    }
  }
}

async function onAssetListClick(event) {
  const button = event.target.closest("button[data-action]");
  if (!button || !state.selectedProjectId) {
    return;
  }
  const assetId = String(button.dataset.assetId || "");
  const asset = state.assets.find((item) => item.asset_id === assetId);
  if (!asset) {
    showToast("That asset is no longer available.", true);
    return;
  }

  try {
    if (button.dataset.action === "edit-asset") {
      const nextLabel = window.prompt("Update the asset label.", asset.label || "");
      if (nextLabel === null) {
        return;
      }
      const label = nextLabel.trim();
      if (!label) {
        showToast("Asset label cannot be empty.", true);
        return;
      }
      await api(`/api/projects/${state.selectedProjectId}/assets/${assetId}`, {
        method: "PATCH",
        body: JSON.stringify({ label }),
      });
      showToast("Asset label updated.");
      await reloadSelectedProject();
      setWorkspaceSection("inputs");
      return;
    }

    if (button.dataset.action === "delete-asset") {
      const confirmed = window.confirm(
        `Remove "${asset.label}" from this item? Any linked sources and remix jobs created from it will also be removed.`
      );
      if (!confirmed) {
        return;
      }
      const result = await api(`/api/projects/${state.selectedProjectId}/assets/${assetId}`, {
        method: "DELETE",
      });
      const removedSources = result?.removed_source_ids?.length || 0;
      showToast(
        removedSources
          ? `Removed asset and ${removedSources} linked source${removedSources === 1 ? "" : "s"}.`
          : "Asset removed."
      );
      await reloadSelectedProject();
      setWorkspaceSection("inputs");
    }
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onSourceListClick(event) {
  const button = event.target.closest("button[data-action]");
  if (!button || !state.selectedProjectId) {
    return;
  }
  const sourceId = String(button.dataset.sourceId || "");
  const source = state.sources.find((item) => item.source_id === sourceId);
  if (!source) {
    showToast("That source is no longer available.", true);
    return;
  }

  try {
    if (button.dataset.action === "edit-source") {
      const nextTitle = window.prompt("Update the source title.", source.title || "");
      if (nextTitle === null) {
        return;
      }
      const title = nextTitle.trim();
      if (!title) {
        showToast("Source title cannot be empty.", true);
        return;
      }
      const payload = { title };
      if (source.kind === "youtube_url") {
        const nextUrl = window.prompt("Update the YouTube URL for this source.", source.source_url || "");
        if (nextUrl === null) {
          return;
        }
        payload.youtube_url = nextUrl.trim();
      }
      await api(`/api/projects/${state.selectedProjectId}/sources/${sourceId}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      showToast(source.kind === "youtube_url" ? "Source updated and re-ingested." : "Source title updated.");
      await reloadSelectedProject();
      setWorkspaceSection("inputs");
      return;
    }

    if (button.dataset.action === "delete-source") {
      const confirmed = window.confirm(
        `Remove "${source.title}" from this item? Any clip analysis jobs built from it will also be removed.`
      );
      if (!confirmed) {
        return;
      }
      const result = await api(`/api/projects/${state.selectedProjectId}/sources/${sourceId}`, {
        method: "DELETE",
      });
      const removedJobs = result?.removed_clip_job_ids?.length || 0;
      showToast(
        removedJobs
          ? `Source removed and ${removedJobs} linked clip job${removedJobs === 1 ? "" : "s"} cleared.`
          : "Source removed."
      );
      await reloadSelectedProject();
      setWorkspaceSection("inputs");
    }
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onRegenerateFromInputs() {
  if (!state.selectedProjectId || !state.selectedProject) {
    showToast("Select an item first.", true);
    return;
  }
  const feature = currentFeatureContext();
  if (feature === "clip_remix_studio") {
    const form = new FormData(els.analyzeClipJobForm);
    const sourceId = String(form.get("source_id") || "").trim() || state.sources[0]?.source_id || "";
    if (!sourceId) {
      showToast("Add or choose a source first.", true);
      return;
    }
    try {
      const sourceTitle = state.sources.find((source) => source.source_id === sourceId)?.title || "Selected source";
      const analysisMode = String(form.get("analysis_mode") || "viral_intelligence");
      const subtitlePreset = String(form.get("subtitle_preset") || "clean");
      state.activeWorkspaceSection = "build";
      state.clipJobAnalyzePending = {
        sourceId,
        sourceTitle,
        analysisMode,
        subtitlePreset,
      };
      renderClipJobs();
      const job = await api(`/api/projects/${state.selectedProjectId}/clip-jobs/analyze`, {
        method: "POST",
        body: JSON.stringify({
          source_id: sourceId,
          preferred_clip_count: Number(form.get("preferred_clip_count") || 6),
          analysis_mode: analysisMode,
          framing_mode: form.get("framing_mode") || "auto",
          subtitle_preset: subtitlePreset,
          min_clip_seconds: Number(form.get("min_clip_seconds") || 10),
          max_clip_seconds: Number(form.get("max_clip_seconds") || 24),
        }),
      });
      state.clipJobAnalyzePending = null;
      state.selectedClipJobId = job.clip_job_id;
      showToast("Clip analysis regenerated from the current inputs.");
      await reloadSelectedProject();
      setWorkspaceSection("build");
      return;
    } catch (error) {
      state.clipJobAnalyzePending = null;
      renderClipJobs();
      showToast(error.message, true);
      return;
    }
  }

  if (shouldGatePlotOnCharacters()) {
    setWorkspaceSection("inputs");
    showToast("Generate the constant cast first. Plot generation unlocks after the character set is ready.", true);
    return;
  }

  const brief = String(state.recipe?.master_brief || "").trim();
  if (!brief) {
    showToast("Add a brief before regenerating from inputs.", true);
    return;
  }
  try {
    await api(`/api/projects/${state.selectedProjectId}/briefs/refine`, {
      method: "POST",
      body: JSON.stringify({
        master_brief: state.recipe?.master_brief || "",
        reference_urls: state.recipe?.reference_urls || [],
        attachment_asset_ids: state.assets.map((asset) => asset.asset_id),
        note: "Regenerated from Inputs tab.",
        regenerate_ideas: true,
        initial_idea_count: Number(els.generateIdeasForm?.count?.value || 4),
      }),
    });
    showToast("Ideas regenerated from the current inputs.");
    await reloadSelectedProject();
    setWorkspaceSection("build");
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onGenerateIdeas(event) {
  event.preventDefault();
  if (!state.selectedProjectId) {
    showToast("Select a generative project first.", true);
    return;
  }
  if (shouldGatePlotOnCharacters()) {
    setWorkspaceSection("inputs");
    showToast("Generate the constant cast first. Plot ideas unlock after the character set is ready.", true);
    return;
  }
  const form = new FormData(event.currentTarget);
  try {
    await api(`/api/projects/${state.selectedProjectId}/ideas/generate`, {
      method: "POST",
      body: JSON.stringify({ count: Number(form.get("count") || 4) }),
    });
    const route = currentRouteConfig();
    showToast(
      route.kind === "auto_ai"
        ? "Trend scan refreshed and ideas generated."
        : route.kind === "custom"
          ? "Custom ideas generated."
          : "Ideas generated."
    );
    await reloadSelectedProject();
  } catch (error) {
    showToast(error.message, true);
  }
}

async function onCreateEpisode(event) {
  event.preventDefault();
  if (!state.selectedProjectId) {
    showToast("Select a generative project first.", true);
    return;
  }
  if (shouldGatePlotOnCharacters()) {
    setWorkspaceSection("inputs");
    showToast("Generate the constant cast first. Draft creation unlocks after the character set is ready.", true);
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
    showToast(
      route.kind === "meme"
        ? "Draft created."
        : route.kind === "custom"
          ? "Custom draft created."
          : route.kind === "auto_ai"
            ? "Auto AI draft created."
            : "Episode created."
    );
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
  if (state.clipJobAnalyzePending) {
    showToast("Source analysis is already running.", true);
    return;
  }
  const form = new FormData(event.currentTarget);
  const selectedSourceId = String(form.get("source_id") || "").trim() || state.sources[0]?.source_id || "";
  if (!selectedSourceId) {
    showToast("Add or choose a source first.", true);
    return;
  }
  const sourceTitle = state.sources.find((source) => source.source_id === selectedSourceId)?.title || "Selected source";
  const analysisMode = String(form.get("analysis_mode") || "viral_intelligence");
  const subtitlePreset = String(form.get("subtitle_preset") || "clean");
  const submitButton = event.currentTarget.querySelector('button[type="submit"]');
  const previousButtonLabel = submitButton?.textContent || "Analyze source";
  try {
    state.activeWorkspaceSection = "build";
    state.clipJobAnalyzePending = {
      sourceId: selectedSourceId,
      sourceTitle,
      analysisMode,
      subtitlePreset,
    };
    if (submitButton) {
      submitButton.disabled = true;
      submitButton.textContent = "Analyzing...";
    }
    renderClipJobs();
    await new Promise((resolve) => window.requestAnimationFrame(() => window.setTimeout(resolve, 0)));
    const job = await api(`/api/projects/${state.selectedProjectId}/clip-jobs/analyze`, {
      method: "POST",
      body: JSON.stringify({
        source_id: selectedSourceId,
        preferred_clip_count: Number(form.get("preferred_clip_count") || 5),
        analysis_mode: analysisMode,
        framing_mode: form.get("framing_mode") || "auto",
        subtitle_preset: subtitlePreset,
        min_clip_seconds: Number(form.get("min_clip_seconds") || 10),
        max_clip_seconds: Number(form.get("max_clip_seconds") || 24),
      }),
    });
    state.clipJobAnalyzePending = null;
    state.selectedClipJobId = job.clip_job_id;
    showToast("Clip analysis completed.");
    await reloadSelectedProject();
  } catch (error) {
    state.clipJobAnalyzePending = null;
    renderClipJobs();
    showToast(error.message, true);
  } finally {
    if (submitButton) {
      submitButton.disabled = false;
      submitButton.textContent = previousButtonLabel;
    }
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

  if (integration?.codex_chatgpt_provider_available) {
    showToast(
      "Codex is already signed in with ChatGPT, so the app can use the local Codex bridge without an OpenAI API key. Add a local OpenAI key only if you want the direct API fallback too.",
      false
    );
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
  const outputIds = selectedPublishOutputIds();
  if (!outputIds.length) {
    showToast("Choose a finished clip first.", true);
    return;
  }
  try {
    const payload = {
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
    };
    const jobs = [];
    for (const outputId of outputIds) {
      const job = await api(`/api/projects/${state.selectedProjectId}/outputs/publish`, {
        method: "POST",
        body: JSON.stringify({
          output_id: outputId,
          ...payload,
        }),
      });
      jobs.push(job);
    }
    const blockedLogin = jobs.some((job) => job?.metadata?.status === "uploader_login_required");
    const invalidOptions = jobs.some((job) => job?.metadata?.status === "uploader_invalid_options");
    showToast(
      blockedLogin
        ? "Publish is blocked until you log into TikTok in the uploader."
        : invalidOptions
          ? "TikTok rejected those publish options. Check schedule and visibility."
          : jobs.length === 1
            ? "Publish job queued."
            : `Queued ${jobs.length} TikTok publish jobs.`
    );
    await reloadSelectedProject();
    await loadTikTokUploaderStatus();
    setWorkspaceSection("publish");
  } catch (error) {
    showToast(error.message, true);
  }
}

function onPublishOutputChecklistChange(event) {
  const checkbox = event.target.closest("[data-publish-output-id]");
  if (!checkbox) {
    return;
  }
  const outputId = String(checkbox.getAttribute("data-publish-output-id") || "").trim();
  if (!outputId) {
    return;
  }
  const selected = new Set(state.publishSelectedOutputIds || []);
  if (checkbox.checked) {
    selected.add(outputId);
  } else {
    selected.delete(outputId);
  }
  state.publishSelectedOutputIds = Array.from(selected);
  if (els.publishEpisodeForm?.output_id && checkbox.checked) {
    els.publishEpisodeForm.output_id.value = outputId;
  }
  renderPublishOutputChecklist(collectPublishableOutputs());
}

function onSelectAllPublishOutputs() {
  const outputs = collectPublishableOutputs();
  state.publishSelectedOutputIds = outputs.map((output) => output.id);
  if (els.publishEpisodeForm?.output_id && outputs.length) {
    els.publishEpisodeForm.output_id.value = outputs[0].id;
  }
  renderPublishOutputChecklist(outputs);
}

function onClearPublishOutputs() {
  state.publishSelectedOutputIds = [];
  renderPublishOutputChecklist(collectPublishableOutputs());
}

function selectedPublishOutputIds() {
  const outputs = collectPublishableOutputs();
  const selected = (state.publishSelectedOutputIds || []).filter((id) => outputs.some((output) => output.id === id));
  if (selected.length) {
    return selected;
  }
  const form = els.publishEpisodeForm;
  const single = String(form?.output_id?.value || "").trim() || outputs[0]?.id || "";
  return single ? [single] : [];
}

function onPrimaryPublishOutputChange(event) {
  const outputId = String(event.target?.value || "").trim();
  if (!outputId) {
    return;
  }
  const selected = new Set(state.publishSelectedOutputIds || []);
  selected.add(outputId);
  state.publishSelectedOutputIds = Array.from(selected);
  renderPublishOutputChecklist(collectPublishableOutputs());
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
      : route.kind === "custom"
        ? "custom project"
        : route.kind === "auto_ai"
          ? "Auto AI lab"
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
  const custom = recipe === "custom_mode";
  const autoAi = recipe === "auto_ai_mode";

  els.projectFeatureInput.value = feature;
  els.openHomeView.classList.toggle("is-active", route.kind === "home");
  els.openGenerativeStudio.classList.toggle("is-active", ["generative_home", "series", "meme", "custom", "auto_ai"].includes(route.kind));
  els.openRemixStudio.classList.toggle("is-active", route.kind === "remix");

  els.chooserGenerativeCard.classList.toggle("hidden", route.kind !== "home");
  els.chooserRemixStudioCard.classList.toggle("hidden", route.kind !== "home");
  els.chooserSeriesCard.classList.toggle("hidden", route.kind !== "generative_home");
  els.chooserMemeCard.classList.toggle("hidden", route.kind !== "generative_home");
  els.chooserCustomCard.classList.toggle("hidden", route.kind !== "generative_home");
  els.chooserAutoAiCard.classList.toggle("hidden", route.kind !== "generative_home");
  els.chooserRemixCard.classList.add("hidden");
  els.chooserEditorialRemixCard.classList.add("hidden");

  els.recipeFieldLabel.textContent = "Generative format";
  if (route.recipe) {
    els.recipeFamilySelect.value = route.recipe;
  } else {
    els.recipeFamilySelect.value = normalizeGenerativeRecipe(els.recipeFamilySelect.value);
  }
  els.recipeFamilySelect.disabled = true;
  els.recipeFieldWrapper.classList.add("hidden");
  els.clipRemixSetupFields.classList.add("hidden");

  if (route.kind === "series") {
    els.briefEyebrow.textContent = "3D SERIES SETUP";
    els.briefTitle.textContent = "Create a new show from a master brief";
    els.briefNote.textContent = "Write what you want the show to be, then the next step is character generation so the cast stays constant before plot and episode drafting.";
    els.briefNameLabel.textContent = "Show name";
    els.masterBriefLabel.textContent = "Show brief";
    els.referenceUrlsLabel.textContent = "Reference URLs";
    els.createBriefSubmitButton.textContent = "Create show";
  } else if (route.kind === "meme") {
    els.briefEyebrow.textContent = "MEME LAB SETUP";
    els.briefTitle.textContent = "Create a new meme lab";
    els.briefNote.textContent = "Write what you want the meme lab to make, then generate the constant character set before concepts and drafts.";
    els.briefNameLabel.textContent = "Meme lab name";
    els.masterBriefLabel.textContent = "Meme brief";
    els.referenceUrlsLabel.textContent = "Reference URLs";
    els.createBriefSubmitButton.textContent = "Create meme lab";
  } else if (route.kind === "custom") {
    els.briefEyebrow.textContent = "CUSTOM MODE SETUP";
    els.briefTitle.textContent = "Create a fully custom content project";
    els.briefNote.textContent =
      "Describe exactly what you want to make. After this brief step, you generate the constant cast first, then move into plot and drafts.";
    els.briefNameLabel.textContent = "Project name";
    els.masterBriefLabel.textContent = "Custom brief";
    els.referenceUrlsLabel.textContent = "Reference and inspiration URLs";
    els.createBriefSubmitButton.textContent = "Create custom project";
  } else if (route.kind === "auto_ai") {
    els.briefEyebrow.textContent = "AUTO AI MODE SETUP";
    els.briefTitle.textContent = "Create an Auto AI trend lab";
    els.briefNote.textContent =
      "Set the topic focus and guardrails, then generate the constant cast first. After that, Auto AI Mode will research trends and turn them into plot ideas plus drafts.";
    els.briefNameLabel.textContent = "Auto AI lab name";
    els.masterBriefLabel.textContent = "Auto AI brief";
    els.referenceUrlsLabel.textContent = "Topics, communities, or seed URLs";
    els.createBriefSubmitButton.textContent = "Create Auto AI lab";
  } else if (route.kind === "generative_home") {
    els.studioEyebrow.textContent = "GENERATIVE";
    els.studioTitle.textContent = "What kind of generative content do you want to make?";
    els.studioNote.textContent = "Choose the pipeline that matches how much structure or autonomy you want.";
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
  const codexBridgeAvailable = Boolean(integration?.codex_chatgpt_provider_available);
  const hasGeneratedKey = Boolean(integration?.codex_chatgpt_generated_api_key);
  els.settingsOpenAiButton.classList.toggle("is-connected", connected);
  if (connected) {
    els.settingsOpenAiButton.textContent = integration?.can_disconnect_locally ? "Disconnect local OpenAI key" : "OpenAI available";
    els.settingsOpenAiStatus.textContent =
      `OpenAI text generation is available via ${humanizeIntegrationSource(source)} using ${integration?.model || "the configured model"}. It acts as the fallback if Gemini is not connected.`;
  } else if (codexBridgeAvailable) {
    els.settingsOpenAiButton.textContent = "Add local OpenAI API key";
    els.settingsOpenAiStatus.textContent = hasGeneratedKey
      ? "Codex is signed in with ChatGPT and this machine has a generated OpenAI platform key, but the app is currently using the Codex bridge instead of the direct API path."
      : "Codex is signed in with ChatGPT, so the app can use the local Codex bridge for AI text without an OpenAI API key. This machine does not currently have a generated OpenAI platform key for direct API fallback.";
  } else {
    els.settingsOpenAiButton.textContent = "Connect OpenAI";
    els.settingsOpenAiStatus.textContent =
      "No OpenAI key is connected yet, and no local Codex ChatGPT bridge is available. Use the button below if you want an API-key fallback when Gemini OAuth is unavailable.";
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

function isGeneratedCharacterAsset(asset) {
  const tags = Array.isArray(asset?.tags) ? asset.tags : [];
  const generationStep = String(asset?.metadata?.generation_step || "").trim();
  return generationStep === "character_studio" || tags.includes("generated-cast");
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
    custom_mode: "Custom Mode",
    auto_ai_mode: "Auto AI Mode",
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

function friendlyClipJobError(job) {
  const rawError = String(job?.error || "").trim();
  if (!rawError) {
    return "The export renderer failed before the short could be written.";
  }
  const lower = rawError.toLowerCase();
  if (lower.includes("transcript") && lower.includes("could not run")) {
    return "AI clip selection could not run because this source did not have usable transcript cues.";
  }
  if (
    lower.includes("parsed_crop") ||
    lower.includes("error reinitializing filters") ||
    lower.includes("failed to inject frame into filter network") ||
    lower.includes("invalid argument")
  ) {
    return "The vertical reframing step failed while exporting this short. The clip could not be cropped cleanly into portrait format.";
  }
  if (
    lower.includes("subtitles=") ||
    lower.includes("subtitle file") ||
    (lower.includes("subtit") && lower.includes("no such file"))
  ) {
    return "The exporter failed while burning subtitles into the short.";
  }
  if (lower.includes("no such file or directory")) {
    return "The exporter could not find one of the files it needed for this short.";
  }
  if (lower.includes("permission denied")) {
    return "The exporter was blocked from writing the finished short to disk.";
  }
  return "The renderer hit a media-processing error while building this short.";
}

function clipJobTechnicalError(job) {
  return String(job?.metadata?.ffmpeg_error_tail || job?.error || "").trim();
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
    return `Render failed: ${friendlyClipJobError(job)}`;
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
  if (kind === "custom") {
    return "CUSTOM MODE";
  }
  if (kind === "auto_ai") {
    return "AUTO AI MODE";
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
  if (kind === "custom") {
    return "New custom project";
  }
  if (kind === "auto_ai") {
    return "New Auto AI lab";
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
  if (kind === "custom") {
    return "Delete custom project";
  }
  if (kind === "auto_ai") {
    return "Delete Auto AI lab";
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
  if (route.kind === "custom") {
    return recipe === "custom_mode";
  }
  if (route.kind === "auto_ai") {
    return recipe === "auto_ai_mode";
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
