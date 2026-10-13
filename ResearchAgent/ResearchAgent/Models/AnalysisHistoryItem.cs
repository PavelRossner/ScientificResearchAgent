namespace ResearchAgent.Models
{
    public class AnalysisHistoryItem
    {
        public string Id { get; set; } = "";
        public string Question { get; set; } = "";
        public string SearchSource { get; set; } = "";
        public string AnalysisMode { get; set; } = "";
        public int? QueryLimit { get; set; }
        public int? PapersPerQuery { get; set; }
        public int? MaxTotalPapers { get; set; }
        public bool IsReanalysis { get; set; }
        public bool IsFavorite { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Status { get; set; } = "Completed";
        public string RecordType { get; set; } = "";
    }
}
