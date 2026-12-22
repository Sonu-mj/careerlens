export type ResumeSectionType =
  | "contact_information"
  | "professional_summary"
  | "technical_skills"
  | "soft_skills"
  | "education"
  | "experience"
  | "internships"
  | "projects"
  | "certifications"
  | "achievements"
  | "other";

export interface PageMetadata {
  page_number: number;
  char_count: number;
  word_count: number;
  line_count: number;
  text: string;
}

export interface DetectedSection {
  section_type: ResumeSectionType;
  heading: string;
  page_numbers: number[];
  line_count: number;
  content: string;
  content_preview: string;
}

export interface LayoutSignals {
  page_count: number;
  word_count: number;
  char_count: number;
  bullet_count: number;
  has_tables: boolean;
  multi_column_suspected: boolean;
  image_only_suspected: boolean;
}

export interface ParsedResumeResponse {
  source_filename: string;
  file_type: "pdf" | "docx";
  file_size_bytes: number;
  extracted_text: string;
  masked_preview_text: string;
  pages: PageMetadata[];
  sections: DetectedSection[];
  layout_signals: LayoutSignals;
  privacy_notice: string;
}
