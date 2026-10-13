using System.Text.Json;

namespace ResearchAgent.Models
{
    public class SaveResearchSummaryRequest
    {
        public string Title { get; set; } = "";
        public string ResearchTopic { get; set; } = "";
        public string PaperRequest { get; set; } = "";
        public string Purpose { get; set; } = "";
        public int? TargetWords { get; set; }
        public int? MaxPages { get; set; }
        public string RequiredSections { get; set; } = "";
        public JsonElement Summary { get; set; }
    }
}
