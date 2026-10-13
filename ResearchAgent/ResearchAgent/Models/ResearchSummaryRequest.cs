namespace ResearchAgent.Models
{
    public class ResearchSummaryRequest
    {
        public string ResearchTopic { get; set; } = "";
        public string PaperRequest { get; set; } = "";
        public string Purpose { get; set; } = "";
        public int? TargetWords { get; set; }
        public int? MaxPages { get; set; }
        public string RequiredSections { get; set; } = "";
    }
}
