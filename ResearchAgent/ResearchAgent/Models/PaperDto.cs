using System.Text.Json;

namespace ResearchAgent.Models
{
    public class PaperDto
    {
        public string? Title { get; set; }
        public List<string>? Authors { get; set; }
        public string? Year { get; set; }
        public string? Journal { get; set; }
        public string? Volume { get; set; }
        public string? Issue { get; set; }
        public string? Pages { get; set; }
        public string? Doi { get; set; }
        public string? Pmid { get; set; }
        public string? Abstract { get; set; }
        public List<string>? FoundBy { get; set; }
        public string? Source { get; set; }
        public List<Dictionary<string, JsonElement>> Attachments { get; set; } = [];
    }
}
