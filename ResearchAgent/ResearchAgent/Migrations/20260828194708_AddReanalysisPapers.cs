using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ResearchAgent.Migrations
{
    /// <inheritdoc />
    public partial class AddReanalysisPapers : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "PubmedPapersJson",
                table: "Analyses",
                type: "TEXT",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "ZoteroPapersJson",
                table: "Analyses",
                type: "TEXT",
                nullable: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "PubmedPapersJson",
                table: "Analyses");

            migrationBuilder.DropColumn(
                name: "ZoteroPapersJson",
                table: "Analyses");
        }
    }
}
