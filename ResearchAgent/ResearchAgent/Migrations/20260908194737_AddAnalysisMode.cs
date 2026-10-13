using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ResearchAgent.Migrations
{
    /// <inheritdoc />
    public partial class AddAnalysisMode : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "AnalysisMode",
                table: "Analyses",
                type: "TEXT",
                nullable: false,
                defaultValue: "");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "AnalysisMode",
                table: "Analyses");
        }
    }
}
