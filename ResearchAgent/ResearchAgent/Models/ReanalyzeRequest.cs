namespace ResearchAgent.Models
{
    public class ReanalyzeRequest
    {
        public string Question { get; set; } = "";
        public string AnalysisMode { get; set; } = "evidence";
        public List<PaperDto> ZoteroPapers { get; set; } = [];
        public List<PaperDto> PubmedPapers { get; set; } = [];
        public List<string> ExcludedPapers { get; set; } = [];

        // Papers manually added by the user
        public List<PaperDto> ManuallyAddedPapers { get; set; } = [];

        // Papers manually removed from re-analysis
        public List<string> RemovedPaperIds { get; set; } = [];

        // Papers explicitly added to the final critical review
        public List<string> ReviewIncludedPapers { get; set; } = [];

        // Papers explicitly removed from the final critical review
        public List<string> ReviewExcludedPapers { get; set; } = [];
    }
}
