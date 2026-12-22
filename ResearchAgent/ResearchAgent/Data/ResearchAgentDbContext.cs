using Microsoft.EntityFrameworkCore;
using ResearchAgent.Models;

namespace ResearchAgent.Data
{
    public class ResearchAgentDbContext : DbContext
    {
        public ResearchAgentDbContext(
            DbContextOptions<ResearchAgentDbContext> options)
            : base(options)
        {
        }

        public DbSet<ResearchAnalysis> Analyses =>
            Set<ResearchAnalysis>();

        public DbSet<ResearchSummary> ResearchSummaries { get; set; }

        public DbSet<GrantProposal> GrantProposals { get; set; }
    }
}
