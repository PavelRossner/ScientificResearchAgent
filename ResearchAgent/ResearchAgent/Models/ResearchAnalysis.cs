namespace ResearchAgent.Models
{
    public class ResearchAnalysis
    {
        public Guid Id { get; set; }
        public string? JobId { get; set; }
        public string Question { get; set; } = string.Empty;
        public string? SearchSource { get; set; }
        public string AnalysisMode { get; set; } = "evidence";
        public int? QueryLimit { get; set; }
        public int? PapersPerQuery { get; set; }
        public int? MaxTotalPapers { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Status { get; set; } = "Running";
        public bool IsReanalysis { get; set; }
        public bool IsFavorite { get; set; }
        public Guid? ParentAnalysisId { get; set; }

        // Complete FastAPI result stored as JSON
        public string? ResultJson { get; set; }

        // Papers used for this analysis
        public string? ZoteroPapersJson { get; set; }
        public string? PubmedPapersJson { get; set; }

        // Papers manually added by the user
        public string? ManuallyAddedPapersJson { get; set; }
        public string? RemovedPaperIdsJson { get; set; }

        public string? ReviewIncludedPapersJson { get; set; }
        public string? ReviewExcludedPapersJson { get; set; }
    }
}
