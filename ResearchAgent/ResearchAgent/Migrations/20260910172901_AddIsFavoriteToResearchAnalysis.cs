using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace ResearchAgent.Migrations
{
    /// <inheritdoc />
    public partial class AddIsFavoriteToResearchAnalysis : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<bool>(
                name: "IsFavorite",
                table: "Analyses",
                type: "INTEGER",
                nullable: false,
                defaultValue: false);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "IsFavorite",
                table: "Analyses");
        }
    }
}
