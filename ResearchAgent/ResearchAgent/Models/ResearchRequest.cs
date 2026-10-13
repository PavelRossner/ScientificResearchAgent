namespace ResearchAgent.Models
{
    public class ResearchRequest
    {
        public string Question { get; set; } = "";
        public string SearchSource { get; set; } = "both";
        public string AnalysisMode { get; set; } = "evidence";
        public int QueryLimit { get; set; } = 5;
        public int PapersPerQuery { get; set; } = 20;
        public int MaxTotalPapers { get; set; } = 100;
    }
}
