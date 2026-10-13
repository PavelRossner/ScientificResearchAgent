namespace ResearchAgent.Models
{
    public class ResearchSummary
    {
        public int Id { get; set; }
        public string? UserId { get; set; } = "";
        public string Title { get; set; } = "";
        public string ResearchTopic { get; set; } = "";
        public string PaperRequest { get; set; } = "";
        public string Purpose { get; set; } = "";
        public int? TargetWords { get; set; }
        public int? MaxPages { get; set; }
        public string RequiredSections { get; set; } = "";
        public string SummaryJson { get; set; } = "";
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }
}
