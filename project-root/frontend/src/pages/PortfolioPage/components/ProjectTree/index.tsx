// src/pages/PortfolioPage/components/ProjectTree/index.tsx
import React from 'react';
import { Project, Document } from '../../types/portfolio';
import { StatusBadge } from '../StatusBadge';

interface ProjectTreeProps {
  projects: Project[];
  selectedProject: Project | null;
  selectedDocument: Document | null;
  onSelectProject: (project: Project) => void;
  onSelectDocument: (document: Document) => void;
}

export const ProjectTree: React.FC<ProjectTreeProps> = ({
  projects,
  selectedProject,
  selectedDocument,
  onSelectProject,
  onSelectDocument,
}) => {
  return (
    <div className="flex flex-col h-full bg-[var(--bg-app)]">
      <div className="px-4 py-3 border-b border-[var(--border-default)]">
        <h2 className="text-lg font-semibold text-[var(--text-primary)]">Проекты</h2>
      </div>
      
      <div className="flex-1 overflow-y-auto">
        {projects.map((project) => (
          <div key={project.id} className="border-b border-[var(--border-default)]">
            <button
              onClick={() => onSelectProject(project)}
              className={`w-full px-4 py-3 text-left hover:bg-[var(--bg-hover)] transition-colors ${
                selectedProject?.id === project.id ? 'bg-[var(--bg-surface)]' : ''
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-medium text-[var(--text-primary)] truncate">
                  {project.name}
                </span>
                <span
                  className={`w-2 h-2 rounded-full ${
                    project.status === 'active'
                      ? 'bg-green-500'
                      : project.status === 'completed'
                      ? 'bg-blue-500'
                      : 'bg-yellow-500'
                  }`}
                />
              </div>
            </button>
            
            {selectedProject?.id === project.id && (
              <div className="bg-[var(--bg-surface)]">
                {project.documents.map((doc) => (
                  <button
                    key={doc.id}
                    onClick={() => onSelectDocument(doc)}
                    className={`w-full px-4 py-2 text-left hover:bg-[var(--bg-hover)] transition-colors border-l-2 ${
                      selectedDocument?.id === doc.id
                        ? 'bg-[var(--bg-surface-2)] border-[#4F7A4C]'
                        : 'border-transparent'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-[var(--text-primary)] truncate">
                        {doc.name}
                      </span>
                      <StatusBadge status={doc.status} size="sm" />
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};
