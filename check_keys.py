import json

with open('frontend/src/i18n/translations/en.json', 'r', encoding='utf-8') as f:
    en = json.load(f)

def get_nested(d, key):
    parts = key.split('.')
    for p in parts:
        if isinstance(d, dict) and p in d:
            d = d[p]
        else:
            return None
    return d

needed = [
    'repository.deleteConfirm','repository.deleteFailed',
    'upload.page.adminRepository','upload.page.title','upload.page.description',
    'upload.page.onlyPdfError','upload.page.selectPdfError','upload.page.titleRequiredError',
    'upload.page.successWithTitle','upload.page.redirecting','upload.page.clickToChange',
    'upload.page.clickToBrowse','upload.page.orDragDrop','upload.page.fileLimit',
    'upload.page.category','upload.page.categories.act','upload.page.categories.landmarkCase',
    'upload.page.categories.judgment','upload.page.titleLabel','upload.page.titlePlaceholder',
    'upload.page.descriptionLabel','upload.page.descriptionPlaceholder',
    'upload.page.citation','upload.page.citationPlaceholder','upload.page.year',
    'upload.page.yearPlaceholder','upload.page.court','upload.page.courtPlaceholder',
    'upload.page.tags','upload.page.tagsPlaceholder','upload.page.submitting','upload.page.submit',
    'upload.caseResearch.eyebrow','upload.caseResearch.title','upload.caseResearch.description',
    'upload.caseResearch.match','upload.caseResearch.onlyPdfError','upload.caseResearch.maximumFileError',
    'upload.caseResearch.selectPdfError','upload.caseResearch.titleRequiredError',
    'upload.caseResearch.selectCaseTypeError','upload.caseResearch.success','upload.caseResearch.uploadFailed',
    'upload.caseResearch.uploadSection','upload.caseResearch.pdfOnly',
    'upload.caseResearch.caseInfo','upload.caseResearch.caseTypeLabel',
    'upload.caseResearch.categories.act','upload.caseResearch.categories.landmarkCase',
    'upload.caseResearch.categories.judgment',
    'upload.caseResearch.caseTitleLabel','upload.caseResearch.caseTitlePlaceholder',
    'upload.caseResearch.year','upload.caseResearch.citation','upload.caseResearch.court',
    'upload.caseResearch.selectCourt','upload.caseResearch.tags','upload.caseResearch.tagPlaceholder',
    'upload.caseResearch.summary','upload.caseResearch.summaryPlaceholder',
    'upload.caseResearch.submitLoading','upload.caseResearch.submit',
    'upload.caseResearch.similarCasesFound','upload.caseResearch.clickToBrowse',
    'upload.caseResearch.orDragDrop','upload.caseResearch.clickToChange',
    'research.page.title','research.page.description','research.page.aiDecisionSupport',
    'research.page.viewJudgment','research.page.startModeResearch','research.page.citizenPrompt',
    'research.page.investigationPrompt','research.page.defaultPrompt',
    'research.page.citizenPlaceholder','research.page.investigationPlaceholder',
    'research.page.defaultPlaceholder','research.page.resultCount',
    'research.legalPrinciple','research.caseDetail.backToSearch','research.caseDetail.couldNotLoad',
    'research.caseDetail.goBack','research.caseDetail.viewCase','research.caseDetail.addSuccess',
    'research.caseDetail.addFailed','research.caseDetail.adding','research.caseDetail.added',
    'research.caseDetail.downloadGenerating','research.caseDetail.pdfNotGenerated',
    'research.caseDetail.pdfServerError','research.caseDetail.pdfDownloadFailed',
    'research.caseDetail.viewOnIndianKanoon','research.caseDetail.actsSectionsMentioned',
    'research.caseDetail.factsOfCase','research.caseDetail.legalIssuesInvolved',
    'research.caseDetail.finalJudgmentOrder','research.caseDetail.fullJudgmentText',
    'research.caseDetail.aiLegalAnalysis','research.caseDetail.similarCasesCount',
    'research.caseDetail.applicability',
    'modeFeatures.availableInMode','modeFeatures.comingSoonInMode','modeFeatures.accessNow',
    'judge.ui.eyebrow','judge.ui.comparison.judgmentA','judge.ui.comparison.judgmentB',
    'judge.ui.comparison.compare',
    'judgmentComparisonPage.clear','judgmentComparisonPage.searchJudgment',
    'judgmentComparisonPage.restrictedTitle','judgmentComparisonPage.restrictedMessage',
    'judgmentComparisonPage.goBack','judgmentComparisonPage.switchMode',
    'judgmentComparisonPage.selectBoth','judgmentComparisonPage.compareLoading',
    'judgmentComparisonPage.comparisonFailedShort','judgmentComparisonPage.comparisonFailed',
    'judgmentComparisonPage.compareTwoTitle','judgmentComparisonPage.comparisonDescription',
    'judgmentComparisonPage.overallSemanticSimilarity','judgmentComparisonPage.match',
    'judgmentComparisonPage.basedOnEmbeddings','judgmentComparisonPage.chunksVs',
    'judgmentComparisonPage.keySimilarities','judgmentComparisonPage.similarityAnalysis',
    'judgmentComparisonPage.similarityScore','judgmentComparisonPage.commonElements',
    'judgmentComparisonPage.commonLegalIssues','judgmentComparisonPage.argumentSimilarity',
    'judgmentComparisonPage.commonStatutes','judgmentComparisonPage.noCommonStatutes',
    'judgmentComparisonPage.onlyInJudgmentA','judgmentComparisonPage.onlyInJudgmentB',
    'judgmentComparisonPage.none','judgmentComparisonPage.statuteSimilarity',
    'judgmentComparisonPage.commonPrecedents','judgmentComparisonPage.noCommonPrecedents',
    'judgmentComparisonPage.precedentSimilarity','judgmentComparisonPage.judgmentAReasoning',
    'judgmentComparisonPage.judgmentBReasoning','judgmentComparisonPage.legalApproach',
    'judgmentComparisonPage.reasoningSimilarity','judgmentComparisonPage.judgmentAOutcome',
    'judgmentComparisonPage.judgmentBOutcome','judgmentComparisonPage.outcomeSimilarity',
    'judgmentComparisonPage.semanticMatches','judgmentComparisonPage.semanticSimilarity',
    'judgmentComparisonPage.strongMatch','judgmentComparisonPage.noSemanticMatches',
    'judgmentComparisonPage.tabs.overview','judgmentComparisonPage.tabs.facts',
    'judgmentComparisonPage.tabs.issues','judgmentComparisonPage.tabs.arguments',
    'judgmentComparisonPage.tabs.statutes','judgmentComparisonPage.tabs.precedents',
    'judgmentComparisonPage.tabs.reasoning','judgmentComparisonPage.tabs.outcome',
    'judgmentComparisonPage.tabs.matches',
    'judgmentComparisonPage.similarity.high','judgmentComparisonPage.similarity.moderate',
    'judgmentComparisonPage.similarity.low',
]
missing = [k for k in needed if get_nested(en, k) is None]
print(f'Missing: {len(missing)}')
for k in missing:
    print(k)
