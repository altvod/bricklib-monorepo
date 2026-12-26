export { loadModels } from "./model-browser.js";
import { createDrafts } from "./editor/drafts.js";
import { createOperations } from "./editor/operations.js";
import { createStructure } from "./editor/structure.js";
import { createBrowser } from "./editor/browser.js";
import { createPreview } from "./editor/preview.js";
import { createEditing } from "./editor/editing.js";
import { createTags } from "./editor/tags.js";
import { createInspector } from "./editor/inspector.js";
import { createExports } from "./editor/exports.js";
import { createConnectionEditor } from "./editor/connection-editor.js";
import { createVideoEditor } from "./editor/video-editor.js";
import { createDocumentEditor } from "./editor/document-editor.js";
import { createStyleEditor } from "./editor/style-editor.js";
import { createControls } from "./editor/controls.js";
import { createAssets } from "./editor/assets.js";
import { createVideo } from "./editor/video.js";
import { createGeometry } from "./editor/geometry.js";
import { createLighting } from "./editor/lighting.js";
import { createPageFormat } from "./editor/page-format.js";
import { createPreviewControls } from "./editor/preview-controls.js";
import { createShell } from "./editor/shell.js";

// Resolve editor callbacks only on invocation, after every panel is wired.
const actions = {};
Object.assign(actions, createDrafts({
  handleSourceEditorInput: (...args) => actions.handleSourceEditorInput(...args),
  renderEditor: (...args) => actions.renderEditor(...args),
  renderEditorTabsOnly: (...args) => actions.renderEditorTabsOnly(...args),
}));
Object.assign(actions, createOperations({
  collapseAllTreeNodes: (...args) => actions.collapseAllTreeNodes(...args),
  expandAllTreeNodes: (...args) => actions.expandAllTreeNodes(...args),
  openStructureContextMenu: (...args) => actions.openStructureContextMenu(...args),
  openTagCloud: (...args) => actions.openTagCloud(...args),
  openTreeNode: (...args) => actions.openTreeNode(...args),
}));
Object.assign(actions, createStructure({
  openAsset: (...args) => actions.openAsset(...args),
  openAssetCreateCopyModal: (...args) => actions.openAssetCreateCopyModal(...args),
  openProjectFile: (...args) => actions.openProjectFile(...args),
  renderAssets: (...args) => actions.renderAssets(...args),
  renderTree: (...args) => actions.renderTree(...args),
}));
Object.assign(actions, createBrowser({
  appendPreviewOverlayControls: (...args) => actions.appendPreviewOverlayControls(...args),
  observePreviewElement: (...args) => actions.observePreviewElement(...args),
  openAsset: (...args) => actions.openAsset(...args),
  openProjectFile: (...args) => actions.openProjectFile(...args),
  refreshAssetPreviewDisplays: (...args) => actions.refreshAssetPreviewDisplays(...args),
}));
Object.assign(actions, createPreview({
  redrawPreviewContent: (...args) => actions.redrawPreviewContent(...args),
  enqueueAssetPreview: (...args) => actions.enqueueAssetPreview(...args),
  renderAssetPreview: (...args) => actions.renderAssetPreview(...args),
  renderEditor: (...args) => actions.renderEditor(...args),
  renderTree: (...args) => actions.renderTree(...args),
}));
Object.assign(actions, createEditing({
  handleSourceEditorInput: (...args) => actions.handleSourceEditorInput(...args),
  initializeAssetPreviewsIn: (...args) => actions.initializeAssetPreviewsIn(...args),
  initializeBamsStepPreviewsIn: (...args) => actions.initializeBamsStepPreviewsIn(...args),
  openStagedActionModal: (...args) => actions.openStagedActionModal(...args),
  reloadProjectData: (...args) => actions.reloadProjectData(...args),
  renderActiveModal: (...args) => actions.renderActiveModal(...args),
  renderEditorTab: (...args) => actions.renderEditorTab(...args),
  renderEditorTabsOnly: (...args) => actions.renderEditorTabsOnly(...args),
  renderEditorTitle: (...args) => actions.renderEditorTitle(...args),
  renderEditorWorkspace: (...args) => actions.renderEditorWorkspace(...args),
  renderPrimaryEditorView: (...args) => actions.renderPrimaryEditorView(...args),
  renderTagCloudPanel: (...args) => actions.renderTagCloudPanel(...args),
  syncAndRenderSelection: (...args) => actions.syncAndRenderSelection(...args),
}));
Object.assign(actions, createTags({
  openAsset: (...args) => actions.openAsset(...args),
  reloadProjectData: (...args) => actions.reloadProjectData(...args),
  applyStructuredAssetDraft: (...args) => actions.applyStructuredAssetDraft(...args),
  redrawPreviewContent: (...args) => actions.redrawPreviewContent(...args),
  handleSourceEditorInput: (...args) => actions.handleSourceEditorInput(...args),
  initializeAssetPreview: (...args) => actions.initializeAssetPreview(...args),
  loadBrowserItems: (...args) => actions.loadBrowserItems(...args),
  performCheckActiveTab: (...args) => actions.performCheckActiveTab(...args),
  performReloadActiveTab: (...args) => actions.performReloadActiveTab(...args),
  performRevertActiveTab: (...args) => actions.performRevertActiveTab(...args),
  performSaveActiveTab: (...args) => actions.performSaveActiveTab(...args),
  queueBamsStepPreviews: (...args) => actions.queueBamsStepPreviews(...args),
  renderAssetCreateCopyModal: (...args) => actions.renderAssetCreateCopyModal(...args),
  renderAssetReferenceMetadata: (...args) => actions.renderAssetReferenceMetadata(...args),
  renderAssets: (...args) => actions.renderAssets(...args),
  renderCopySettingsModal: (...args) => actions.renderCopySettingsModal(...args),
  renderDiagnostics: (...args) => actions.renderDiagnostics(...args),
  renderDocumentPagePreviewModal: (...args) => actions.renderDocumentPagePreviewModal(...args),
  renderEditor: (...args) => actions.renderEditor(...args),
  renderEditorTabsOnly: (...args) => actions.renderEditorTabsOnly(...args),
  renderManualStepPreviewModal: (...args) => actions.renderManualStepPreviewModal(...args),
  renderPageFormatPreviewModal: (...args) => actions.renderPageFormatPreviewModal(...args),
  renderPreviewPane: (...args) => actions.renderPreviewPane(...args),
  renderSourcePanel: (...args) => actions.renderSourcePanel(...args),
  renderStructuredEditorPanel: (...args) => actions.renderStructuredEditorPanel(...args),
  renderTree: (...args) => actions.renderTree(...args),
}));
Object.assign(actions, createInspector({
  applyStructuredAssetDraft: (...args) => actions.applyStructuredAssetDraft(...args),
  saveActiveTab: (...args) => actions.saveActiveTab(...args),
  scheduleEditorPreviewAutoRefresh: (...args) => actions.scheduleEditorPreviewAutoRefresh(...args),
  initializeAssetPreviewsIn: (...args) => actions.initializeAssetPreviewsIn(...args),
  handleSourceEditorInput: (...args) => actions.handleSourceEditorInput(...args),
  loadBrowserItems: (...args) => actions.loadBrowserItems(...args),
  openAsset: (...args) => actions.openAsset(...args),
  refreshEditorDraftPreview: (...args) => actions.refreshEditorDraftPreview(...args),
  reloadProjectData: (...args) => actions.reloadProjectData(...args),
  renderActiveModal: (...args) => actions.renderActiveModal(...args),
  renderAssets: (...args) => actions.renderAssets(...args),
  renderBamsCompanion: (...args) => actions.renderBamsCompanion(...args),
  renderBrickGeometryCompanion: (...args) => actions.renderBrickGeometryCompanion(...args),
  renderDocumentExportPane: (...args) => actions.renderDocumentExportPane(...args),
  renderDocumentPreviewPane: (...args) => actions.renderDocumentPreviewPane(...args),
  renderEditor: (...args) => actions.renderEditor(...args),
  renderEditorTabsOnly: (...args) => actions.renderEditorTabsOnly(...args),
  renderPageFormatPreviewControls: (...args) => actions.renderPageFormatPreviewControls(...args),
  renderTree: (...args) => actions.renderTree(...args),
  renderVideoExportPane: (...args) => actions.renderVideoExportPane(...args),
  setEditorPreviewAutoRefresh: (...args) => actions.setEditorPreviewAutoRefresh(...args),
  setupModalOverlayDismiss: (...args) => actions.setupModalOverlayDismiss(...args),
  syncAndRenderSelection: (...args) => actions.syncAndRenderSelection(...args),
}));
Object.assign(actions, createExports({
  initializeAssetPreviewsIn: (...args) => actions.initializeAssetPreviewsIn(...args),
  openAsset: (...args) => actions.openAsset(...args),
  reloadProjectData: (...args) => actions.reloadProjectData(...args),
  redrawPreviewContent: (...args) => actions.redrawPreviewContent(...args),
  applyStructuredAssetDraft: (...args) => actions.applyStructuredAssetDraft(...args),
  openDocumentPagePreviewModal: (...args) => actions.openDocumentPagePreviewModal(...args),
  renderAssetSettingsCopyTarget: (...args) => actions.renderAssetSettingsCopyTarget(...args),
  renderBrickGeometryEditor: (...args) => actions.renderBrickGeometryEditor(...args),
  renderCameraPresetEditor: (...args) => actions.renderCameraPresetEditor(...args),
  renderConnectionPortEditor: (...args) => actions.renderConnectionPortEditor(...args),
  renderConnectionPrimitiveEditor: (...args) => actions.renderConnectionPrimitiveEditor(...args),
  renderDocumentEditor: (...args) => actions.renderDocumentEditor(...args),
  renderDocumentExportProfileEditor: (...args) => actions.renderDocumentExportProfileEditor(...args),
  renderEditableAssetReference: (...args) => actions.renderEditableAssetReference(...args),
  renderEditor: (...args) => actions.renderEditor(...args),
  renderLightingPresetEditor: (...args) => actions.renderLightingPresetEditor(...args),
  renderManualAnimationStyleEditor: (...args) => actions.renderManualAnimationStyleEditor(...args),
  renderManualStyleEditor: (...args) => actions.renderManualStyleEditor(...args),
  renderMaterialEditor: (...args) => actions.renderMaterialEditor(...args),
  renderMaterializedBrickCompanion: (...args) => actions.renderMaterializedBrickCompanion(...args),
  renderPageFormatEditor: (...args) => actions.renderPageFormatEditor(...args),
  renderPageFormatPreviewPane: (...args) => actions.renderPageFormatPreviewPane(...args),
  renderScenePresetEditor: (...args) => actions.renderScenePresetEditor(...args),
  renderTransformTemplateEditor: (...args) => actions.renderTransformTemplateEditor(...args),
  renderVariableEditor: (...args) => actions.renderVariableEditor(...args),
  renderVideoEditor: (...args) => actions.renderVideoEditor(...args),
  renderVideoExportProfileEditor: (...args) => actions.renderVideoExportProfileEditor(...args),
}));
Object.assign(actions, createConnectionEditor({
  openAsset: (...args) => actions.openAsset(...args),
  applyBrickGeometryDraft: (...args) => actions.applyBrickGeometryDraft(...args),
  applyConnectionPortDraft: (...args) => actions.applyConnectionPortDraft(...args),
  applyConnectionPrimitiveDraft: (...args) => actions.applyConnectionPrimitiveDraft(...args),
  applyVariableDraft: (...args) => actions.applyVariableDraft(...args),
  renderEditableAssetReference: (...args) => actions.renderEditableAssetReference(...args),
  renderEditor: (...args) => actions.renderEditor(...args),
  setupBrickGeometryConnectionDropTarget: (...args) => actions.setupBrickGeometryConnectionDropTarget(...args),
  setupBrickGeometryConnectionRowDropTarget: (...args) => actions.setupBrickGeometryConnectionRowDropTarget(...args),
  updateDocumentExportProfileDraft: (...args) => actions.updateDocumentExportProfileDraft(...args),
  updateMaterialDraft: (...args) => actions.updateMaterialDraft(...args),
}));
Object.assign(actions, createVideoEditor({
  makeCollapsibleCompanionSection: (...args) => actions.makeCollapsibleCompanionSection(...args),
  renderDocumentDistanceField: (...args) => actions.renderDocumentDistanceField(...args),
  renderDocumentLayerList: (...args) => actions.renderDocumentLayerList(...args),
  renderDocumentNumberField: (...args) => actions.renderDocumentNumberField(...args),
  renderDocumentSectionAddBox: (...args) => actions.renderDocumentSectionAddBox(...args),
  renderDocumentSectionEnumField: (...args) => actions.renderDocumentSectionEnumField(...args),
  renderDocumentSectionInsertZone: (...args) => actions.renderDocumentSectionInsertZone(...args),
  renderDocumentSectionPageNumberingEditor: (...args) => actions.renderDocumentSectionPageNumberingEditor(...args),
  renderDocumentSectionPaginationEditor: (...args) => actions.renderDocumentSectionPaginationEditor(...args),
  renderDocumentTextField: (...args) => actions.renderDocumentTextField(...args),
  renderEditableAssetReference: (...args) => actions.renderEditableAssetReference(...args),
  renderEditor: (...args) => actions.renderEditor(...args),
  setupDocumentSectionDropTarget: (...args) => actions.setupDocumentSectionDropTarget(...args),
  updateDocumentDraft: (...args) => actions.updateDocumentDraft(...args),
  updateDocumentSection: (...args) => actions.updateDocumentSection(...args),
  updateDocumentSectionPath: (...args) => actions.updateDocumentSectionPath(...args),
  updateDocumentSectionSourceField: (...args) => actions.updateDocumentSectionSourceField(...args),
  updateManualAnimationStyleDraft: (...args) => actions.updateManualAnimationStyleDraft(...args),
  updateManualAnimationTagOverride: (...args) => actions.updateManualAnimationTagOverride(...args),
  updateVideoClip: (...args) => actions.updateVideoClip(...args),
  updateVideoDraft: (...args) => actions.updateVideoDraft(...args),
  updateVideoExportProfileDraft: (...args) => actions.updateVideoExportProfileDraft(...args),
  updateVideoLayer: (...args) => actions.updateVideoLayer(...args),
}));
Object.assign(actions, createDocumentEditor({
  applyStructuredAssetDraft: (...args) => actions.applyStructuredAssetDraft(...args),
  makeCollapsibleCompanionSection: (...args) => actions.makeCollapsibleCompanionSection(...args),
  renderEditableAssetReference: (...args) => actions.renderEditableAssetReference(...args),
  renderEditor: (...args) => actions.renderEditor(...args),
  renderManualAdditionSymbolEditor: (...args) => actions.renderManualAdditionSymbolEditor(...args),
  renderManualRenderStyleSetEditor: (...args) => actions.renderManualRenderStyleSetEditor(...args),
  updateManualStyleDraft: (...args) => actions.updateManualStyleDraft(...args),
}));
Object.assign(actions, createStyleEditor({
  applyCameraPresetDraft: (...args) => actions.applyCameraPresetDraft(...args),
  applyLightingPresetDraft: (...args) => actions.applyLightingPresetDraft(...args),
  makeCollapsibleCompanionSection: (...args) => actions.makeCollapsibleCompanionSection(...args),
  renderEditableAssetReference: (...args) => actions.renderEditableAssetReference(...args),
  updateManualStyleDraft: (...args) => actions.updateManualStyleDraft(...args),
  updateScenePresetDraft: (...args) => actions.updateScenePresetDraft(...args),
}));
Object.assign(actions, createControls({
  applyMaterializedBrickDraft: (...args) => actions.applyMaterializedBrickDraft(...args),
  applyTransformTemplateDraft: (...args) => actions.applyTransformTemplateDraft(...args),
  ensurePortMatchOptions: (...args) => actions.ensurePortMatchOptions(...args),
  openReferenceItem: (...args) => actions.openReferenceItem(...args),
  renderCompanionReferenceButton: (...args) => actions.renderCompanionReferenceButton(...args),
  renderEditor: (...args) => actions.renderEditor(...args),
  scheduleEditorPreviewAutoRefresh: (...args) => actions.scheduleEditorPreviewAutoRefresh(...args),
  updatePageFormatDraft: (...args) => actions.updatePageFormatDraft(...args),
}));
Object.assign(actions, createAssets({
  applyStructuredAssetDraft: (...args) => actions.applyStructuredAssetDraft(...args),
}));
Object.assign(actions, createVideo({
  applyStructuredAssetDraft: (...args) => actions.applyStructuredAssetDraft(...args),
}));
Object.assign(actions, createGeometry({
  applyStructuredAssetDraft: (...args) => actions.applyStructuredAssetDraft(...args),
}));
Object.assign(actions, createLighting({
  applyStructuredAssetDraft: (...args) => actions.applyStructuredAssetDraft(...args),
}));
Object.assign(actions, createPageFormat({
  applyStructuredAssetDraft: (...args) => actions.applyStructuredAssetDraft(...args),
  refreshPageFormatPreviews: (...args) => actions.refreshPageFormatPreviews(...args),
}));
Object.assign(actions, createPreviewControls({
  redrawPreviewContent: (...args) => actions.redrawPreviewContent(...args),
  openManualStepPreviewModal: (...args) => actions.openManualStepPreviewModal(...args),
  openReferenceItem: (...args) => actions.openReferenceItem(...args),
  renderEditableAssetReference: (...args) => actions.renderEditableAssetReference(...args),
  renderEditor: (...args) => actions.renderEditor(...args),
  renderReferenceItem: (...args) => actions.renderReferenceItem(...args),
  scheduleEditorPreviewAutoRefresh: (...args) => actions.scheduleEditorPreviewAutoRefresh(...args),
  syncAndRenderSelection: (...args) => actions.syncAndRenderSelection(...args),
}));
Object.assign(actions, createShell({
  loadBrowserItems: (...args) => actions.loadBrowserItems(...args),
  renderOverview: (...args) => actions.renderOverview(...args),
  renderTree: (...args) => actions.renderTree(...args),
}));

export const { appendPreviewOverlayControls, applyBrickGeometryDraft, applyCameraPresetDraft, applyConnectionPortDraft, applyConnectionPrimitiveDraft, applyLightingPresetDraft, applyMaterializedBrickDraft, applyStructuredAssetDraft, applyTransformTemplateDraft, applyVariableDraft, checkActiveTab, closeTab, collapseAllTreeNodes, enqueueAssetPreview, ensurePortMatchOptions, expandAllTreeNodes, handleSourceEditorInput, initializeAssetPreview, initializeAssetPreviewsIn, initializeBamsStepPreviewsIn, loadBrowserItems, makeCollapsibleCompanionSection, observePreviewElement, openAsset, openAssetCreateCopyModal, openDocumentPagePreviewModal, openManualStepPreviewModal, openProjectFile, openReferenceItem, openStagedActionModal, openStructureContextMenu, openTagCloud, openTreeNode, performCheckActiveTab, performReloadActiveTab, performRevertActiveTab, performSaveActiveTab, queueBamsStepPreviews, refreshAssetPreviewDisplays, refreshEditorDraftPreview, refreshPageFormatPreviews, reloadProjectData, renderActiveModal, renderAssetCreateCopyModal, renderAssetPreview, renderAssetReferenceMetadata, renderAssetSettingsCopyTarget, renderAssets, renderBamsCompanion, renderBamsStepPreviewElement, renderBrickGeometryCompanion, renderBrickGeometryEditor, renderCameraPresetEditor, renderCompanionReferenceButton, renderConnectionPortEditor, renderConnectionPrimitiveEditor, renderCopySettingsModal, renderDiagnostics, renderDocumentDistanceField, renderDocumentEditor, renderDocumentExportPane, renderDocumentExportProfileEditor, renderDocumentLayerList, renderDocumentNumberField, renderDocumentPagePreviewModal, renderDocumentPreviewPane, renderDocumentSectionAddBox, renderDocumentSectionEnumField, renderDocumentSectionInsertZone, renderDocumentSectionPageNumberingEditor, renderDocumentSectionPaginationEditor, renderDocumentTextField, renderEditableAssetReference, renderEditor, renderEditorTab, renderEditorTabsOnly, renderEditorTitle, renderEditorWorkspace, renderLightingPresetEditor, renderManualAdditionSymbolEditor, renderManualAnimationStyleEditor, renderManualRenderStyleSetEditor, renderManualStepPreviewModal, renderManualStyleEditor, renderMaterialEditor, renderMaterializedBrickCompanion, renderOverview, renderPageFormatEditor, renderPageFormatPreviewControls, renderPageFormatPreviewModal, renderPageFormatPreviewPane, renderPreviewPane, renderPrimaryEditorView, renderReferenceItem, renderScenePresetEditor, renderSourcePanel, renderStructuredEditorPanel, renderTagCloudPanel, renderTransformTemplateEditor, renderTree, renderVariableEditor, renderVideoEditor, renderVideoExportPane, renderVideoExportProfileEditor, saveActiveTab, scheduleEditorPreviewAutoRefresh, setEditorPreviewAutoRefresh, setupBrickGeometryConnectionDropTarget, setupBrickGeometryConnectionRowDropTarget, setupDocumentSectionDropTarget, setupModalOverlayDismiss, syncAndRenderSelection, updateDocumentDraft, updateDocumentExportProfileDraft, updateDocumentSection, updateDocumentSectionPath, updateDocumentSectionSourceField, updateManualAnimationStyleDraft, updateManualAnimationTagOverride, updateManualStyleDraft, updateMaterialDraft, updatePageFormatDraft, updateScenePresetDraft, updateVideoClip, updateVideoDraft, updateVideoExportProfileDraft, updateVideoLayer } = actions;
