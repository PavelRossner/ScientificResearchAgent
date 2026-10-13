namespace ResearchAgent.Models
{
    public class GrantProposal
    {
        public int Id { get; set; }
        public string? UserId { get; set; }
        public string Title { get; set; } = "";
        public string Hypothesis { get; set; } = "";
        public string SourceText { get; set; } = "";
        public string ProposalLength { get; set; } = "";
        public int? TargetWords { get; set; }
        public int? MaxPages { get; set; }
        public string RequiredSections { get; set; } = "";
        public string ProposalJson { get; set; } = "";
        public DateTime CreatedAt { get; set; }
    }
}
