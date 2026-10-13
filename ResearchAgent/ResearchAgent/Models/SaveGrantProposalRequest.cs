using System.Text.Json;

namespace ResearchAgent.Models
{
    public class SaveGrantProposalRequest
    {
        public string Title { get; set; } = "";
        public string Hypothesis { get; set; } = "";
        public string SourceText { get; set; } = "";
        public string ProposalLength { get; set; } = "";
        public int? TargetWords { get; set; }
        public int? MaxPages { get; set; }
        public string RequiredSections { get; set; } = "";
        public JsonElement Proposal { get; set; }
    }
}
