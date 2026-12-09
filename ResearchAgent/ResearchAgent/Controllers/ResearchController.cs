using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using ResearchAgent.Data;
using ResearchAgent.Models;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;

namespace ResearchAgent.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class ResearchController : ControllerBase
    {
        private readonly HttpClient httpClient;
        private readonly ResearchAgentDbContext db;
        private readonly IHostApplicationLifetime lifetime;

        private static readonly JsonSerializerOptions JsonOptions = new JsonSerializerOptions
        {
            PropertyNamingPolicy =
            JsonNamingPolicy.CamelCase
        };

        public ResearchController(IHttpClientFactory httpClientFactory, ResearchAgentDbContext db, IHostApplicationLifetime lifetime)
        {
            httpClient = httpClientFactory.CreateClient("ResearchApi");
            this.db = db;
            this.lifetime = lifetime;
        }


        [HttpPost("analyze")]
        public async Task<IActionResult> Analyze(ResearchRequest request)
        {
            try
            {
                HttpResponseMessage response = await httpClient.PostAsJsonAsync("http://127.0.0.1:8000/analyze", request);

                string result = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    return StatusCode((int)response.StatusCode, result);
                }

                JsonElement jobResponse = JsonSerializer.Deserialize<JsonElement>(result);

                string? jobId = jobResponse.GetProperty("jobId").GetString();

                ResearchAnalysis analysis = new ResearchAnalysis
                {
                    Id = Guid.NewGuid(),
                    JobId = jobId,
                    Question = request.Question,
                    SearchSource = request.SearchSource,
                    AnalysisMode = request.AnalysisMode,
                    QueryLimit = request.QueryLimit,
                    PapersPerQuery = request.PapersPerQuery,
                    MaxTotalPapers = request.MaxTotalPapers,
                    CreatedAt = DateTime.UtcNow,
                    CompletedAt = null,
                    Status = "Running",
                    ResultJson = null
                };

                db.Analyses.Add(analysis);

                await db.SaveChangesAsync();

                return Content(result, "application/json");
            }

            catch (Exception ex)
            {
                return StatusCode(500, ex.Message);
            }
        }


        [HttpPost("reanalyze")]
        public async Task<IActionResult> Reanalyze(ReanalyzeRequest request)
        {
            try
            {
                HttpResponseMessage response = await httpClient.PostAsJsonAsync("http://127.0.0.1:8000/reanalyze", request);

                string result = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    return StatusCode(
                        (int)response.StatusCode,
                        result
                    );
                }


                JsonElement jobResponse = JsonSerializer.Deserialize<JsonElement>(result);

                string? jobId = jobResponse.GetProperty("jobId").GetString();

                ResearchAnalysis analysis = new ResearchAnalysis
                {
                    Id = Guid.NewGuid(),
                    JobId = jobId,
                    Question = request.Question,
                    SearchSource = null,
                    AnalysisMode = request.AnalysisMode,
                    QueryLimit = null,
                    PapersPerQuery = null,
                    MaxTotalPapers = null,
                    CreatedAt = DateTime.UtcNow,
                    CompletedAt = null,
                    Status = "Running",
                    IsReanalysis = true,
                    ResultJson = null,

                    ZoteroPapersJson = JsonSerializer.Serialize(request.ZoteroPapers, JsonOptions),
                    PubmedPapersJson = JsonSerializer.Serialize(request.PubmedPapers, JsonOptions),
                    ManuallyAddedPapersJson = JsonSerializer.Serialize(request.ManuallyAddedPapers, JsonOptions),
                    RemovedPaperIdsJson = JsonSerializer.Serialize(request.RemovedPaperIds, JsonOptions),
                    ReviewIncludedPapersJson = JsonSerializer.Serialize(request.ReviewIncludedPapers, JsonOptions),
                    ReviewExcludedPapersJson = JsonSerializer.Serialize(request.ReviewExcludedPapers, JsonOptions)
                };

                db.Analyses.Add(analysis);

                await db.SaveChangesAsync();

                return Ok(new { jobId = jobId, analysisId = analysis.Id });
            }

            catch (Exception ex)
            {
                return StatusCode(500, ex.Message);
            }
        }



        [HttpGet("progress/{jobId}")]
        public async Task<IActionResult> GetProgress(string jobId)
        {
            try
            {
                HttpResponseMessage response = await httpClient.GetAsync($"http://127.0.0.1:8000/progress/{jobId}");

                string result = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    return StatusCode((int)response.StatusCode, result);
                }



                JsonElement progress = JsonSerializer.Deserialize<JsonElement>(result);

                bool completed = false;

                if (
                    progress.TryGetProperty("completed", out JsonElement completedProperty) && completedProperty.ValueKind == JsonValueKind.True)
                {
                    completed = true;
                }

                if (completed)
                {
                    ResearchAnalysis? analysis = await db.Analyses.FirstOrDefaultAsync(x => x.JobId == jobId);

                    if (analysis != null && analysis.Status != "Completed" && analysis.Status != "Reanalysis Completed")
                    {

                        if (
                            progress.TryGetProperty("result", out JsonElement analysisResult) && analysisResult.ValueKind != JsonValueKind.Null)
                        {
                            analysis.ResultJson = analysisResult.GetRawText();
                        }


                        analysis.Status = analysis.IsReanalysis ? "Reanalysis Completed" : "Completed";

                        analysis.CompletedAt = DateTime.UtcNow;

                        await db.SaveChangesAsync();
                    }
                }

                return Content(result, "application/json");
            }

            catch (Exception ex)
            {
                Console.WriteLine($"[GET PROGRESS ERROR] {ex}");

                return StatusCode(500, ex.Message);
            }
        }


        [HttpPost("cancel/{jobId}")]
        public async Task<IActionResult> CancelAnalysis(string jobId)
        {
            try
            {
                HttpResponseMessage response = await httpClient.PostAsync($"http://127.0.0.1:8000/cancel/{jobId}", null);

                string result = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    return StatusCode((int)response.StatusCode, result);
                }

                return Content(result, "application/json");
            }
            catch (Exception ex)
            {
                return StatusCode(500, ex.Message);
            }
        }


        // Stores local PDF and Web of Science reviews in the existing Analyses table.
        // This reuses ResearchAnalysis.ResultJson, so no new table or migration is required.
        [HttpPost("literature-review/history")]
        public async Task<IActionResult> SaveLiteratureReviewHistory([FromBody] JsonElement request)
        {
            try
            {
                if (!request.TryGetProperty("recordType", out JsonElement recordTypeElement) ||
                    !request.TryGetProperty("question", out JsonElement questionElement) ||
                    !request.TryGetProperty("result", out JsonElement resultElement))
                {
                    return BadRequest(new { error = "recordType, question, and result are required." });
                }

                string? recordType = recordTypeElement.GetString();
                string? question = questionElement.GetString();

                if (recordType != "pdf-literature-review" && recordType != "wos-literature-review")
                    return BadRequest(new { error = "Unsupported literature review type." });

                if (string.IsNullOrWhiteSpace(question))
                    return BadRequest(new { error = "A research question is required." });

                ResearchAnalysis analysis = new ResearchAnalysis
                {
                    Id = Guid.NewGuid(),
                    JobId = null,
                    Question = question.Trim(),
                    SearchSource = recordType == "pdf-literature-review" ? "local-pdf" : "web-of-science",
                    AnalysisMode = recordType,
                    QueryLimit = null,
                    PapersPerQuery = null,
                    MaxTotalPapers = null,
                    CreatedAt = DateTime.UtcNow,
                    CompletedAt = DateTime.UtcNow,
                    Status = "Completed",
                    IsReanalysis = false,
                    IsFavorite = false,
                    ResultJson = resultElement.GetRawText()
                };

                db.Analyses.Add(analysis);
                await db.SaveChangesAsync();

                return Ok(new
                {
                    id = analysis.Id,
                    recordType,
                    question = analysis.Question,
                    createdAt = analysis.CreatedAt
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = $"Could not save literature review history: {ex.Message}" });
            }
        }


        [HttpGet("history")]
        public async Task<IActionResult> GetHistory()
        {
            try
            {
                List<AnalysisHistoryItem> analyses = await db.Analyses.Select(x => new AnalysisHistoryItem
                {
                    Id = x.Id.ToString(),
                    Question = x.Question,
                    SearchSource = x.SearchSource ?? "",
                    AnalysisMode = x.AnalysisMode,
                    QueryLimit = x.QueryLimit,
                    PapersPerQuery = x.PapersPerQuery,
                    MaxTotalPapers = x.MaxTotalPapers,
                    IsReanalysis = x.IsReanalysis,
                    IsFavorite = x.IsFavorite,
                    CreatedAt = DateTime.SpecifyKind(x.CreatedAt, DateTimeKind.Utc),
                    CompletedAt = x.CompletedAt.HasValue ? DateTime.SpecifyKind(x.CompletedAt.Value, DateTimeKind.Utc) : (DateTime?)null,
                    Status = x.Status,
                    RecordType = (x.AnalysisMode == "pdf-literature-review" || x.AnalysisMode == "wos-literature-review")
                        ? x.AnalysisMode
                        : "analysis"
                }).ToListAsync();


                List<AnalysisHistoryItem> researchSummaries = await db.ResearchSummaries.Select(x => new AnalysisHistoryItem
                {
                    Id = x.Id.ToString(),
                    Question = x.ResearchTopic,
                    SearchSource = "zotero",
                    AnalysisMode = "writing",
                    QueryLimit = null,
                    PapersPerQuery = null,
                    MaxTotalPapers = null,
                    IsReanalysis = false,
                    IsFavorite = false,
                    CreatedAt = DateTime.SpecifyKind(x.CreatedAt, DateTimeKind.Utc),
                    CompletedAt = DateTime.SpecifyKind(x.CreatedAt, DateTimeKind.Utc),
                    Status = "Completed",
                    RecordType = "research-summary"
                }).ToListAsync();

                List<AnalysisHistoryItem> grantProposals = await db.GrantProposals.Select(x => new AnalysisHistoryItem
                {
                    Id = x.Id.ToString(),
                    Question = x.Hypothesis,
                    SearchSource = "Zotero",
                    AnalysisMode = "grant",
                    QueryLimit = null,
                    PapersPerQuery = null,
                    MaxTotalPapers = null,
                    IsReanalysis = false,
                    IsFavorite = false,
                    CreatedAt = DateTime.SpecifyKind(x.CreatedAt, DateTimeKind.Utc),
                    CompletedAt = DateTime.SpecifyKind(x.CreatedAt, DateTimeKind.Utc),
                    Status = "Completed",
                    RecordType = "grant-proposal"
                }).ToListAsync();

                List<AnalysisHistoryItem> history = analyses.Concat(researchSummaries).Concat(grantProposals).OrderByDescending(x => x.CreatedAt).ToList();

                return Ok(history);
            }

            catch (Exception error)
            {
                return StatusCode(500, new
                {
                    error = error.Message
                }

                );
            }
        }



        [HttpGet("research-summary/history/{id}")]
        public async Task<IActionResult> GetResearchSummaryHistory(int id)
        {
            try
            {
                ResearchSummary? researchSummary = await db.ResearchSummaries.FirstOrDefaultAsync(x => x.Id == id);

                if (researchSummary == null)
                {
                    return NotFound(new
                    {
                        error = "Research summary not found."
                    }
                    );
                }

                return Ok(
                    new
                    {
                        id = researchSummary.Id,
                        title = researchSummary.Title,
                        researchTopic = researchSummary.ResearchTopic,
                        paperRequest = researchSummary.PaperRequest,
                        purpose = researchSummary.Purpose,
                        targetWords = researchSummary.TargetWords,
                        maxPages = researchSummary.MaxPages,
                        requiredSections = researchSummary.RequiredSections,
                        summary = JsonSerializer.Deserialize<JsonElement>(researchSummary.SummaryJson),
                        createdAt = DateTime.SpecifyKind(researchSummary.CreatedAt, DateTimeKind.Utc)
                    }
                );
            }
            catch (Exception error)
            {
                return StatusCode(500, new
                {
                    error = error.Message
                }
                );
            }
        }


        [HttpGet("grant-proposal/history/{id}")]
        public async Task<IActionResult> GetGrantProposalHistory(int id)
        {
            try
            {
                GrantProposal? grantProposal = await db.GrantProposals.FirstOrDefaultAsync(x => x.Id == id);

                if (grantProposal == null)
                {
                    return NotFound(new
                    {
                        error = "Grant proposal not found."
                    }
                    );
                }

                return Ok(
                    new
                    {
                        id = grantProposal.Id,
                        title = grantProposal.Title,
                        hypothesis = grantProposal.Hypothesis,
                        sourceText = grantProposal.SourceText,
                        proposalLength = grantProposal.ProposalLength,
                        targetWords = grantProposal.TargetWords,
                        maxPages = grantProposal.MaxPages,
                        requiredSections = grantProposal.RequiredSections,
                        proposal = JsonSerializer.Deserialize<JsonElement>(grantProposal.ProposalJson),
                        createdAt = DateTime.SpecifyKind(grantProposal.CreatedAt, DateTimeKind.Utc)
                    }
                );
            }
            catch (Exception error)
            {
                return StatusCode(500, new
                {
                    error = error.Message
                }
                );
            }
        }


        [HttpGet("search-pubmed")]
        public async Task<IActionResult> SearchPubMed([FromQuery] string query, [FromQuery] int limit = 10)
        {
            try
            {
                if (string.IsNullOrWhiteSpace(query))
                {
                    return BadRequest("Search query cannot be empty.");
                }

                limit = Math.Clamp(limit, 1, 20);

                string encodedQuery = Uri.EscapeDataString(query);

                HttpResponseMessage response = await httpClient.GetAsync($"http://127.0.0.1:8000/search-pubmed" + $"?query={encodedQuery}" + $"&limit={limit}");

                string result = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    return StatusCode(
                        (int)response.StatusCode,
                        result
                    );
                }

                return Content(result, "application/json");
            }

            catch (Exception ex)
            {
                return StatusCode(500, ex.Message);
            }
        }



        [HttpGet("history/{id}")]
        public async Task<IActionResult> GetAnalysis(Guid id)
        {
            ResearchAnalysis? analysis = await db.Analyses.FindAsync(id);

            if (analysis == null)
            {
                return NotFound();
            }

            var resultObject = JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(analysis.ResultJson ?? "{}")
                ?? new Dictionary<string, JsonElement>();

            if (!string.IsNullOrEmpty(
                    analysis.ZoteroPapersJson
                ))
            {
                resultObject["zotero_papers"] = JsonSerializer.Deserialize<JsonElement>(analysis.ZoteroPapersJson);
            }

            if (!string.IsNullOrEmpty(
                    analysis.PubmedPapersJson
                ))
            {
                resultObject["pubmed_papers"] = JsonSerializer.Deserialize<JsonElement>(analysis.PubmedPapersJson);
            }

            if (!string.IsNullOrEmpty(analysis.ManuallyAddedPapersJson))
            {
                resultObject["manually_added_papers"] = JsonSerializer.Deserialize<JsonElement>(analysis.ManuallyAddedPapersJson);
            }

            if (!string.IsNullOrEmpty(analysis.RemovedPaperIdsJson))
            {
                resultObject["removed_paper_ids"] = JsonSerializer.Deserialize<JsonElement>(analysis.RemovedPaperIdsJson);
            }

            return Content(JsonSerializer.Serialize(resultObject), "application/json");
        }


        [HttpDelete("history/{id}")]
        public async Task<IActionResult> DeleteAnalysis(Guid id)
        {
            ResearchAnalysis? analysis = await db.Analyses.FindAsync(id);

            if (analysis == null)
            {
                return NotFound();
            }

            db.Analyses.Remove(analysis);

            await db.SaveChangesAsync();

            return NoContent();
        }


        [HttpDelete("research-summary/history/{id}")]
        public async Task<IActionResult> DeleteResearchSummary(int id)
        {
            try
            {
                ResearchSummary? researchSummary = await db.ResearchSummaries.FindAsync(id);

                if (researchSummary == null)
                {
                    return NotFound();
                }

                db.ResearchSummaries.Remove(researchSummary);

                await db.SaveChangesAsync();

                return NoContent();
            }
            catch (Exception error)
            {
                return StatusCode(500, new
                {
                    error = error.Message
                }
                );
            }
        }


        [HttpDelete("grant-proposal/history/{id}")]
        public async Task<IActionResult> DeleteGrantProposal(int id)
        {
            try
            {
                GrantProposal? grantProposal = await db.GrantProposals.FindAsync(id);

                if (grantProposal == null)
                {
                    return NotFound();
                }

                db.GrantProposals.Remove(grantProposal);

                await db.SaveChangesAsync();

                return NoContent();
            }
            catch (Exception error)
            {
                return StatusCode(500, new
                {
                    error = error.Message
                }
                );
            }
        }


        [HttpPut("history/{id}/favorite")]
        public async Task<IActionResult> SetFavorite(Guid id, [FromBody] FavoriteRequest request)
        {
            ResearchAnalysis? analysis = await db.Analyses.FirstOrDefaultAsync(x => x.Id == id);

            if (analysis == null)
            {
                return NotFound();
            }

            analysis.IsFavorite = request.IsFavorite;

            await db.SaveChangesAsync();

            return Ok(new
            {
                success = true,
                isFavorite = analysis.IsFavorite
            });
        }



        [HttpPut("history/{id}/manual-papers")]
        public async Task<IActionResult> SaveManualPapers(Guid id, [FromBody] JsonElement papers)
        {
            ResearchAnalysis? analysis = await db.Analyses.FindAsync(id);

            if (analysis == null)
            {
                return NotFound();
            }

            analysis.ManuallyAddedPapersJson = papers.GetRawText();

            await db.SaveChangesAsync();

            return Ok();
        }


        [HttpPut("history/{id}/removed-papers")]
        public async Task<IActionResult> SaveRemovedPapers(Guid id, [FromBody] JsonElement paperIds)
        {
            ResearchAnalysis? analysis = await db.Analyses.FindAsync(id);

            if (analysis == null)
            {
                return NotFound();
            }

            analysis.RemovedPaperIdsJson = paperIds.GetRawText();

            await db.SaveChangesAsync();

            return Ok();
        }



        [HttpPost("shutdown")]
        public IActionResult Shutdown()
        {
            _ = Task.Run(async () => { await Task.Delay(500); lifetime.StopApplication(); });

            return Ok(new { status = "shutting_down" });
        }



        [HttpGet("settings/openai-key")]
        public async Task<IActionResult> GetOpenAiApiKeyStatus()
        {
            try
            {
                HttpResponseMessage response = await httpClient.GetAsync("http://127.0.0.1:8000/settings/openai-key");

                var content = await response.Content.ReadAsStringAsync();

                return new ContentResult
                {
                    Content = content,
                    ContentType = "application/json",
                    StatusCode = (int)response.StatusCode
                };
            }
            catch (HttpRequestException)
            {
                return StatusCode(503, new
                {
                    configured = false,
                    detail = "Research service is still starting."
                }
                );
            }
        }



        [HttpPost("settings/openai-key")]
        public async Task<IActionResult> SaveOpenAiApiKey([FromBody] OpenAiApiKeyRequest request)
        {
            try
            {
                string json = JsonSerializer.Serialize(
                    new
                    {
                        api_key = request.ApiKey
                    }
                );

                using var content = new StringContent(json, Encoding.UTF8, "application/json");

                HttpResponseMessage response = await httpClient.PostAsync("http://127.0.0.1:8000/settings/openai-key", content);

                string responseContent = await response.Content.ReadAsStringAsync();

                return new ContentResult
                {
                    Content = responseContent,
                    ContentType = "application/json",
                    StatusCode = (int)response.StatusCode
                };
            }
            catch (HttpRequestException)
            {
                return StatusCode(503, new
                {
                    detail = "Research service is not available."
                }
                );
            }
        }



        [HttpPost("grant-proposal")]
        public async Task<IActionResult> GenerateGrantProposal([FromBody] GrantProposalRequest request)
        {
            try
            {
                if (string.IsNullOrWhiteSpace(request.Hypothesis))
                {
                    return BadRequest("Central hypothesis cannot be empty.");
                }

                if (string.IsNullOrWhiteSpace(request.SourceText))
                {
                    return BadRequest("Source text cannot be empty.");
                }

                HttpResponseMessage response = await httpClient.PostAsJsonAsync("http://127.0.0.1:8000/grant-proposal", request);

                string result = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    return StatusCode((int)response.StatusCode, result);
                }

                return Content(result, "application/json");
            }

            catch (HttpRequestException)
            {
                return StatusCode(503,
                    new
                    {
                        detail = "Research service is not available."
                    }
                );
            }

            catch (Exception ex)
            {
                return StatusCode(500, ex.Message);
            }
        }



        [HttpGet("grant-proposal/progress/{jobId}")]
        public async Task<IActionResult> GetGrantProposalProgress(string jobId)
        {
            try
            {
                HttpResponseMessage response = await httpClient.GetAsync($"http://127.0.0.1:8000/grant-proposal/progress/{jobId}");

                string result = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    return StatusCode((int)response.StatusCode, result);
                }

                return Content(result, "application/json");
            }
            catch (HttpRequestException)
            {
                return StatusCode(503, new
                {
                    detail = "Research service is not available."
                }
                );
            }
            catch (Exception ex)
            {
                return StatusCode(500, new
                {
                    detail = ex.Message
                }
                );
            }
        }



        [HttpPost("grant-proposal/save")]
        public async Task<IActionResult> SaveGrantProposal([FromBody] SaveGrantProposalRequest request)
        {
            try
            {
                if (
                    request.Proposal.ValueKind == JsonValueKind.Undefined || request.Proposal.ValueKind == JsonValueKind.Null
                )
                {
                    return BadRequest("Grant proposal data is missing.");
                }

                GrantProposal grantProposal = new GrantProposal
                {
                    UserId = null,
                    Title = request.Title ?? "",
                    Hypothesis = request.Hypothesis ?? "",
                    SourceText = request.SourceText ?? "",
                    ProposalLength = request.ProposalLength ?? "",
                    TargetWords = request.TargetWords,
                    MaxPages = request.MaxPages,
                    RequiredSections = request.RequiredSections ?? "",
                    ProposalJson = request.Proposal.GetRawText(),
                    CreatedAt = DateTime.UtcNow
                };

                db.GrantProposals.Add(grantProposal);

                await db.SaveChangesAsync();

                return Ok(new
                {
                    id = grantProposal.Id,
                    title = grantProposal.Title,
                    createdAt = grantProposal.CreatedAt
                }
                );
            }

            catch (Exception error)
            {
                return StatusCode(500, new
                {
                    error = error.Message
                }
                );
            }
        }



        [HttpPost("research-summary")]
        public async Task<IActionResult> ResearchSummary([FromBody] ResearchSummaryRequest request)
        {
            try
            {
                HttpResponseMessage response = await httpClient.PostAsJsonAsync("http://127.0.0.1:8000/research-summary", request);

                string responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    return StatusCode((int)response.StatusCode, responseContent);
                }

                return Content(responseContent, "application/json");
            }
            catch (Exception error)
            {
                return StatusCode(500, new
                {
                    error = error.Message
                }
                );
            }
        }



        [HttpGet("research-summary/progress/{jobId}")]
        public async Task<IActionResult> GetResearchSummaryProgress(string jobId)
        {
            try
            {
                HttpResponseMessage response = await httpClient.GetAsync($"http://127.0.0.1:8000/research-summary/progress/{jobId}");

                string responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    return StatusCode((int)response.StatusCode, responseContent);
                }

                return Content(responseContent, "application/json");
            }
            catch (Exception error)
            {
                return StatusCode(500, new
                {
                    error = error.Message
                }
                );
            }
        }



        [HttpPost("research-summary/save")]
        public async Task<IActionResult> SaveResearchSummary([FromBody] SaveResearchSummaryRequest request)
        {
            try
            {
                if (request.Summary.ValueKind == JsonValueKind.Undefined ||
                    request.Summary.ValueKind == JsonValueKind.Null)
                {
                    return BadRequest(
                        "Research summary data is missing."
                    );
                }


                ResearchSummary researchSummary = new ResearchSummary
                {
                    UserId = null,
                    Title = request.Title ?? "",
                    ResearchTopic = request.ResearchTopic ?? "",
                    PaperRequest = request.PaperRequest ?? "",
                    Purpose = request.Purpose ?? "",
                    TargetWords = request.TargetWords,
                    MaxPages = request.MaxPages,
                    RequiredSections = request.RequiredSections ?? "",
                    SummaryJson = request.Summary.GetRawText(),
                    CreatedAt = DateTime.UtcNow
                };

                db.ResearchSummaries.Add(researchSummary);

                await db.SaveChangesAsync();

                return Ok(new
                {
                    id = researchSummary.Id,
                    title = researchSummary.Title,
                    createdAt = researchSummary.CreatedAt
                }
                );
            }

            catch (Exception error)
            {
                return StatusCode(500, new
                {
                    error = error.Message
                }
                );
            }
        }


        [HttpPost("pdf-literature-review")]
        [RequestSizeLimit(110_000_000)]
        public async Task<IActionResult> PdfLiteratureReview([FromForm] string question, [FromForm] List<IFormFile> files)
        {
            if (string.IsNullOrWhiteSpace(question)) return BadRequest("A research question is required.");
            if (files == null || files.Count == 0) return BadRequest("Select at least one PDF file.");

            using var content = new MultipartFormDataContent();
            content.Add(new StringContent(question), "question");
            foreach (var file in files)
            {
                if (file.Length == 0) continue;
                var streamContent = new StreamContent(file.OpenReadStream());
                streamContent.Headers.ContentType = new System.Net.Http.Headers.MediaTypeHeaderValue("application/pdf");
                content.Add(streamContent, "files", Path.GetFileName(file.FileName));
            }

            try
            {
                using var response = await httpClient.PostAsync("http://127.0.0.1:8000/pdf-literature-review", content);
                var result = await response.Content.ReadAsStringAsync();
                return new ContentResult { StatusCode = (int)response.StatusCode, Content = result, ContentType = "application/json" };
            }
            catch (Exception ex) { return StatusCode(502, $"Research service unavailable: {ex.Message}"); }
        }

        public sealed class PdfLiteratureSynthesisRequest
        {
            public string Question { get; set; } = string.Empty;
            public JsonElement Batches { get; set; }
            public JsonElement Articles { get; set; }
        }

        [HttpPost("pdf-literature-review/synthesize")]
        public async Task<IActionResult> SynthesizePdfLiteratureReview([FromBody] JsonElement request)
        {
            if (request.ValueKind != JsonValueKind.Object ||
                !request.TryGetProperty("question", out var question) ||
                string.IsNullOrWhiteSpace(question.GetString()))
                return BadRequest(new { detail = "A research question is required." });

            try
            {
                using var content = new StringContent(request.GetRawText(), Encoding.UTF8, "application/json");
                using var response = await httpClient.PostAsync("http://127.0.0.1:8000/pdf-literature-review/synthesize", content);
                var result = await response.Content.ReadAsStringAsync();
                return new ContentResult { StatusCode = (int)response.StatusCode, Content = result, ContentType = "application/json" };
            }
            catch (Exception ex)
            {
                return StatusCode(502, new { detail = $"Research service unavailable: {ex.Message}" });
            }
        }

        [HttpPost("wos/import-review")]
        [Consumes("multipart/form-data")]
        public async Task<IActionResult> WebOfScienceImportReview(
            IFormFile file,
            [FromForm] string question)
        {
            if (string.IsNullOrWhiteSpace(question)) return BadRequest("A research question is required.");
            if (file == null || file.Length == 0) return BadRequest("Select a Web of Science export file.");

            using var content = new MultipartFormDataContent();
            content.Add(new StringContent(question), "question");
            var streamContent = new StreamContent(file.OpenReadStream());
            streamContent.Headers.ContentType = new System.Net.Http.Headers.MediaTypeHeaderValue("application/octet-stream");
            content.Add(streamContent, "file", Path.GetFileName(file.FileName));

            try
            {
                using var response = await httpClient.PostAsync("http://127.0.0.1:8000/wos-import-review", content);
                var result = await response.Content.ReadAsStringAsync();
                return new ContentResult { StatusCode = (int)response.StatusCode, Content = result, ContentType = "application/json" };
            }
            catch (Exception ex) { return StatusCode(502, $"Research service unavailable: {ex.Message}"); }
        }

    }
}