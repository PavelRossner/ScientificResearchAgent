using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ResearchAgent.Migrations
{
    /// <inheritdoc />
    public partial class RemovePapers : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "RemovedPaperIdsJson",
                table: "Analyses",
                type: "TEXT",
                nullable: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "RemovedPaperIdsJson",
                table: "Analyses");
        }
    }
}
