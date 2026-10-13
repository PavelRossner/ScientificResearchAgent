using System.Text.Json.Serialization;

namespace ResearchAgent.Models
{
    public class GrantProposalRequest
    {
        [JsonPropertyName("hypothesis")]
        public string Hypothesis { get; set; } = string.Empty;

        [JsonPropertyName("source_text")]
        public string SourceText { get; set; } = string.Empty;

        [JsonPropertyName("proposal_length")]
        public string ProposalLength { get; set; } = "concise";

        [JsonPropertyName("target_words")]
        public int? TargetWords { get; set; }

        [JsonPropertyName("max_pages")]
        public int? MaxPages { get; set; }

        [JsonPropertyName("required_sections")]
        public string RequiredSections { get; set; } = "";
    }
}
