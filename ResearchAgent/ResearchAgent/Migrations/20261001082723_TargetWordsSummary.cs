using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ResearchAgent.Migrations
{
    /// <inheritdoc />
    public partial class TargetWordsSummary : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.RenameColumn(
                name: "MaxWords",
                table: "ResearchSummaries",
                newName: "TargetWords");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.RenameColumn(
                name: "TargetWords",
                table: "ResearchSummaries",
                newName: "MaxWords");
        }
    }
}
