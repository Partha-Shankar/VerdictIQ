import { z } from 'zod';

// ── Auth Schemas ───────────────────────────────────────────── //

export const loginSchema = z.object({
  email: z
    .string()
    .min(1, 'Email is required')
    .email('Enter a valid email address'),
  password: z
    .string()
    .min(1, 'Password is required')
    .min(8, 'Password must be at least 8 characters'),
  rememberMe: z.boolean().optional(),
});

export type LoginFormValues = z.infer<typeof loginSchema>;

export const registerSchema = z
  .object({
    firstName: z.string().min(1, 'First name is required').max(50),
    lastName: z.string().min(1, 'Last name is required').max(50),
    email: z.string().min(1, 'Email is required').email('Enter a valid email address'),
    organization: z.string().min(1, 'Chambers / Organization is required').max(100),
    practiceArea: z.enum(
      ['litigation', 'corporate', 'criminal', 'family', 'ip', 'tax', 'real_estate', 'other'],
      { required_error: 'Please select a practice area' }
    ),
    password: z
      .string()
      .min(8, 'Password must be at least 8 characters')
      .regex(/[A-Z]/, 'Must contain at least one uppercase letter')
      .regex(/[0-9]/, 'Must contain at least one number'),
    confirmPassword: z.string().min(1, 'Please confirm your password'),
    terms: z.literal(true, {
      errorMap: () => ({ message: 'You must accept the Terms of Service' }),
    }),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: 'Passwords do not match',
    path: ['confirmPassword'],
  });

export type RegisterFormValues = z.infer<typeof registerSchema>;

// ── Research Schemas ───────────────────────────────────────── //

export const caseFactsSchema = z.object({
  caseFacts: z
    .string()
    .min(50, 'Please provide at least 50 characters of case facts for meaningful AI analysis')
    .max(10000, 'Case facts cannot exceed 10,000 characters'),
});

export type CaseFactsFormValues = z.infer<typeof caseFactsSchema>;

// ── Profile Schemas ────────────────────────────────────────── //

export const updateProfileSchema = z.object({
  firstName: z.string().min(1, 'First name is required').max(50),
  lastName: z.string().min(1, 'Last name is required').max(50),
  organization: z.string().min(1, 'Organization is required').max(100),
  practiceArea: z.enum(
    ['litigation', 'corporate', 'criminal', 'family', 'ip', 'tax', 'real_estate', 'other']
  ),
});

export type UpdateProfileFormValues = z.infer<typeof updateProfileSchema>;

// ── File Validation ────────────────────────────────────────── //

export const PDF_MAX_SIZE_BYTES = 10 * 1024 * 1024; // 10 MB

export function validatePdfFile(file: File): string | null {
  if (file.type !== 'application/pdf') {
    return 'Only PDF files are supported in Phase 1';
  }
  if (file.size > PDF_MAX_SIZE_BYTES) {
    return 'File size must be under 10 MB';
  }
  return null;
}

// ── Change password (same rules as registration; bcrypt accepts at most 72 bytes) ── //
export const changePasswordSchema = z
  .object({
    currentPassword: z.string().min(1, 'Enter your current password'),
    newPassword: z
      .string()
      .min(8, 'Password must be at least 8 characters')
      .regex(/[A-Z]/, 'Must contain at least one uppercase letter')
      .regex(/[0-9]/, 'Must contain at least one number')
      .refine((v) => new TextEncoder().encode(v).length <= 72, 'Password is too long (max 72 bytes)'),
    confirmPassword: z.string().min(1, 'Please confirm your new password'),
  })
  .refine((d) => d.newPassword === d.confirmPassword, { message: 'Passwords do not match', path: ['confirmPassword'] })
  .refine((d) => d.newPassword !== d.currentPassword, { message: 'New password must be different', path: ['newPassword'] });

export type ChangePasswordFormValues = z.infer<typeof changePasswordSchema>;
